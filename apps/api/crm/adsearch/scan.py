"""The search itself (D069): reads the channels of one job page by page, keeps
what the classifier takes for an advertisement, checks that it still exists and
works out what was found for every known day.

Carried over from the runner of the Ads Parser Mini App. The results, the
counters and the position of every page are saved in one transaction, so a
paused, cancelled or interrupted search goes on from the last saved place
without reading or saving anything twice.
"""

import logging
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from crm.adsearch import ai, flood
from crm.adsearch.classifier import ClassifierConfig, classify, short_description
from crm.adsearch.gateway import (
    AccessDeniedError,
    AdGateway,
    ChannelNotFoundError,
    ChannelRef,
    NotConfiguredError,
    RateLimitedError,
    SessionInvalidError,
    TemporaryError,
    get_gateway,
)
from crm.adsearch.identifiers import post_url
from crm.adsearch.intervals import (
    KNOWN,
    Interval,
    build_intervals,
    day_range,
    match_known_dates,
)
from crm.adsearch.models import (
    DATE_MODES,
    AccessStatus,
    AdChannel,
    AdDateOutcome,
    AdScanJob,
    AdScanJobChannel,
    AdScanResult,
    Availability,
    Classification,
    DateOutcomeStatus,
    JobChannelStatus,
    JobStatus,
)
from crm.adsearch.posts import LogicalPost, PostGrouper

logger = logging.getLogger(__name__)

PAGE_SIZE = 100
VERIFY_BATCH = 100
MAX_TEXT = 8000
HEARTBEAT_EVERY = 5.0
# One piece of work of the worker. A search longer than this goes on in the next
# piece: the queue must never hold a task for hours.
DEFAULT_BUDGET_SECONDS = 600.0
CLAIMABLE = (JobStatus.QUEUED, JobStatus.WAITING_RATE_LIMIT)

_AD = (Classification.AD.value, Classification.MANUAL_AD.value)


class _Pause(Exception):  # noqa: N818 - a signal, not an error
    pass


class _Cancel(Exception):  # noqa: N818
    pass


class _Budget(Exception):  # noqa: N818
    """This piece of work is over; the search goes on in the next one."""


def recount(job: AdScanJob) -> None:
    """The numbers of a search always follow from the results actually stored."""
    ads = possible = 0
    for manual, automatic in AdScanResult.objects.filter(
        job=job, availability=Availability.AVAILABLE
    ).values_list("manual_classification", "automatic_classification"):
        effective = manual or automatic
        if effective in _AD:
            ads += 1
        elif effective == Classification.POSSIBLE_AD:
            possible += 1
    job.ads_found, job.possible_ads_found = ads, possible


@dataclass(slots=True)
class _Context:
    job: AdScanJob
    link: AdScanJobChannel
    ref: ChannelRef
    snapshot: dict[str, Any]
    tz: ZoneInfo
    known: list[date]
    checkpoint: dict[str, Any]
    config: ClassifierConfig
    intervals: list[Interval]


_PROGRESS_FIELDS = [
    "channels_total",
    "channels_processed",
    "dates_processed",
    "messages_processed",
    "ads_found",
    "possible_ads_found",
    "ai_checked",
    "ai_failed",
    "errors_count",
    "current_channel",
    "active_seconds",
    "heartbeat_at",
]


def _save_progress(job: AdScanJob) -> None:
    """Save the counters, never the status: a pause or a cancellation a person
    asked for meanwhile must not be written over."""
    job.save(update_fields=_PROGRESS_FIELDS)


class Runner:
    def __init__(
        self,
        gateway: AdGateway,
        *,
        budget_seconds: float = DEFAULT_BUDGET_SECONDS,
        judge: ai.AiJudge | None = None,
    ):
        self.gateway = gateway
        # The language model that judges posts (D072); None: the rules alone.
        self.judge = judge
        self._deadline = time.monotonic() + budget_seconds
        self._last_beat = time.monotonic()

    # ------------------------------------------------------------------ one piece of work
    def run(self, job_id: UUID) -> str:
        """Do a piece of the search. Returns the status the job is left in."""
        claimed = AdScanJob.objects.filter(pk=job_id, status__in=CLAIMABLE).update(
            status=JobStatus.RUNNING, rate_limit_until=None, heartbeat_at=timezone.now()
        )
        if not claimed:
            found = AdScanJob.objects.filter(pk=job_id).values_list("status", flat=True).first()
            return found or "missing"
        job = AdScanJob.objects.get(pk=job_id)
        if job.started_at is None:
            job.started_at = timezone.now()
            job.save(update_fields=["started_at"])
        self._last_beat = time.monotonic()

        final, error, until = JobStatus.FAILED, "", None
        try:
            self.gateway.open()
            try:
                self._process(job)
            finally:
                self.gateway.close()
            final = JobStatus.COMPLETED
            flood.note_account("")
        except _Pause:
            final = JobStatus.PAUSED
        except _Cancel:
            final = JobStatus.CANCELLED
        except _Budget:
            final = JobStatus.QUEUED
        except RateLimitedError as limited:
            final, until = JobStatus.WAITING_RATE_LIMIT, flood.until()
            logger.warning("Ad search %s waits for Telegram: %s s", job_id, limited.seconds)
        except (SessionInvalidError, NotConfiguredError) as broken:
            error = broken.code
            flood.note_account(broken.code)
        except Exception:
            logger.exception("Ad search %s failed", job_id)
            error = "internal_error"

        with transaction.atomic():
            job = AdScanJob.objects.select_for_update().get(pk=job_id)
            recount(job)
            self._account_time(job)
            if final == JobStatus.COMPLETED and job.errors_count:
                final = JobStatus.COMPLETED_WITH_ERRORS
            job.status = final
            job.error_code = error
            job.rate_limit_until = until if final == JobStatus.WAITING_RATE_LIMIT else None
            if final in (
                JobStatus.COMPLETED,
                JobStatus.COMPLETED_WITH_ERRORS,
                JobStatus.FAILED,
                JobStatus.CANCELLED,
            ):
                job.finished_at = timezone.now()
                job.current_channel = ""
            job.save()
        return str(final)

    def _account_time(self, job: AdScanJob) -> None:
        whole = int(time.monotonic() - self._last_beat)  # the fraction is carried over
        job.active_seconds = (job.active_seconds or 0) + whole
        self._last_beat += whole
        job.heartbeat_at = timezone.now()

    def _control(self, job: AdScanJob) -> None:
        """A safe point between two operations: a pause or a cancellation asked
        for by a person is obeyed here, and the piece of work ends here."""
        status = AdScanJob.objects.filter(pk=job.pk).values_list("status", flat=True).get()
        if status == JobStatus.PAUSE_REQUESTED:
            raise _Pause
        if status == JobStatus.CANCEL_REQUESTED:
            raise _Cancel
        if time.monotonic() >= self._deadline:
            raise _Budget
        if time.monotonic() - self._last_beat >= HEARTBEAT_EVERY:
            self._account_time(job)
            job.save(update_fields=["active_seconds", "heartbeat_at"])

    # ------------------------------------------------------------------ the channels
    def _process(self, job: AdScanJob) -> None:
        while True:
            link = (
                AdScanJobChannel.objects.filter(
                    job=job, status__in=[JobChannelStatus.PENDING, JobChannelStatus.RUNNING]
                )
                .order_by("id")
                .first()
            )
            if link is None:
                return
            self._process_channel(job, link)

    def _channel_failed(self, job: AdScanJob, link: AdScanJobChannel, code: str) -> None:
        checkpoint = dict(link.checkpoint or {})
        known_total = len(link.known_dates or []) if job.mode in DATE_MODES else 0
        outcome = (
            DateOutcomeStatus.ACCESS_ERROR
            if code in ("access_error", "not_found", "forbidden")
            else DateOutcomeStatus.CHECK_ERROR
        )
        with transaction.atomic():
            AdDateOutcome.objects.filter(
                job=job, channel_id=link.channel_id, status=DateOutcomeStatus.NOT_CHECKED
            ).update(status=outcome, error_code=code)
            link.status, link.error_code = JobChannelStatus.ERROR, code
            link.save(update_fields=["status", "error_code"])
            job.errors_count += 1
            job.channels_processed += 1
            job.dates_processed += max(0, known_total - int(checkpoint.get("dates_done", 0)))
            self._account_time(job)
            _save_progress(job)
        logger.warning("Ad search %s: channel %s failed (%s)", job.pk, link.channel_id, code)

    def _resolve(self, job: AdScanJob, link: AdScanJobChannel, snapshot: dict[str, Any]) -> bool:
        """Look the channel up in Telegram. False: it cannot be read; the failure
        is recorded and the search goes on with the next channel."""
        try:
            info = self.gateway.resolve_channel(snapshot["lookup_key"])
        except ChannelNotFoundError:
            self._note_channel(link.channel_id, AccessStatus.NOT_FOUND)
            self._channel_failed(job, link, "not_found")
            return False
        except AccessDeniedError:
            self._note_channel(link.channel_id, AccessStatus.UNAVAILABLE)
            self._channel_failed(job, link, "access_error")
            return False
        except TemporaryError:
            self._note_channel(link.channel_id, AccessStatus.TEMP_ERROR)
            self._channel_failed(job, link, "check_error")
            return False
        if not info.is_public:
            # PROVISIONAL (D069): a private channel is not read until the owner
            # decides who may see such channels in a shared list.
            self._note_channel(link.channel_id, AccessStatus.FORBIDDEN, title=info.title)
            self._channel_failed(job, link, "forbidden")
            return False
        with transaction.atomic():
            twin = (
                AdChannel.objects.filter(telegram_channel_id=info.telegram_channel_id)
                .exclude(pk=link.channel_id)
                .exists()
            )
            if not twin:
                AdChannel.objects.filter(pk=link.channel_id).update(
                    telegram_channel_id=info.telegram_channel_id,
                    username=info.username or "",
                    title=info.title[:255],
                    is_public=True,
                    access_status=AccessStatus.OK,
                )
            snapshot.update(
                telegram_channel_id=info.telegram_channel_id,
                username=info.username,
                title=info.title,
            )
            same_in_job = (
                AdScanJobChannel.objects.filter(
                    job=job, snapshot__telegram_channel_id=info.telegram_channel_id
                )
                .exclude(pk=link.pk)
                .exists()
            )
            link.snapshot = snapshot
            if same_in_job:  # written twice, by its name and by its number
                link.status, link.error_code = JobChannelStatus.SKIPPED, "duplicate"
                link.save(update_fields=["snapshot", "status", "error_code"])
                job.channels_total = max(0, job.channels_total - 1)
                job.save(update_fields=["channels_total"])
                return False
            link.save(update_fields=["snapshot"])
            job.current_channel = f"@{info.username}" if info.username else info.title[:255]
            job.save(update_fields=["current_channel"])
        return True

    @staticmethod
    def _note_channel(channel_id: UUID, status: AccessStatus, *, title: str = "") -> None:
        changes: dict[str, Any] = {"access_status": status}
        if title:
            changes["title"] = title[:255]
        AdChannel.objects.filter(pk=channel_id).update(**changes)

    def _process_channel(self, job: AdScanJob, link: AdScanJobChannel) -> None:
        self._control(job)
        snapshot = dict(link.snapshot)
        job.current_channel = (
            f"@{snapshot['username']}"
            if snapshot.get("username")
            else (snapshot.get("title") or snapshot.get("input_identifier") or "")
        )[:255]
        job.save(update_fields=["current_channel"])
        link.status = JobChannelStatus.RUNNING
        link.save(update_fields=["status"])

        if not snapshot.get("telegram_channel_id") and not self._resolve(job, link, snapshot):
            return

        ref = ChannelRef(snapshot["telegram_channel_id"], snapshot.get("username"))
        tz = ZoneInfo(job.timezone)
        known = [date.fromisoformat(day) for day in (link.known_dates or [])]
        assert job.started_at is not None  # noqa: S101 - set when the job was claimed
        if link.intervals is None:
            link.intervals = [
                interval.to_json()
                for interval in build_intervals(
                    job.mode,
                    known_dates=known,
                    tz_name=job.timezone,
                    now=job.started_at,
                    days_before=job.days_before,
                    days_after=job.days_after,
                    date_from=job.date_from,
                    date_to=job.date_to,
                    extra_period=job.options.get("extra_period"),
                )
            ]
            link.save(update_fields=["intervals"])
        checkpoint = {
            "phase": "scan",
            "interval": 0,
            "offset_id": None,
            "date_counts": {},
            "dates_done": 0,
            "limit_reached": False,
            "verify_after": 0,
            **(link.checkpoint or {}),
        }
        context = _Context(
            job=job,
            link=link,
            ref=ref,
            snapshot=snapshot,
            tz=tz,
            known=known,
            checkpoint=checkpoint,
            config=ClassifierConfig(job.classifier_rules),
            intervals=[Interval.from_json(one) for one in link.intervals],
        )
        try:
            if checkpoint["phase"] == "scan":
                self._scan(context)
            if checkpoint["phase"] == "verify":
                self._verify(context)
        except AccessDeniedError:
            return self._channel_failed(job, link, "access_error")
        except ChannelNotFoundError:
            return self._channel_failed(job, link, "not_found")
        except TemporaryError:
            return self._channel_failed(job, link, "check_error")
        self._finish_channel(context)
        return None

    # ------------------------------------------------------------------ reading
    def _covered(self, context: _Context, day: date, completed: int) -> bool | None:
        """True: the day's window is read in full; False: not yet; None: there is
        nothing to read (the day is in the future)."""
        job = context.job
        assert job.started_at is not None  # noqa: S101
        start, end = day_range(
            day - timedelta(days=job.days_before), day + timedelta(days=job.days_after), context.tz
        )
        end = min(end, job.started_at)
        if start >= end:
            return None
        for index, interval in enumerate(context.intervals):
            if (
                interval.kind == KNOWN
                and interval.start is not None
                and interval.start <= start
                and end <= interval.end
            ):
                return index < completed
        return False

    def _dates_done(self, context: _Context, completed: int) -> int:
        if context.job.mode not in DATE_MODES:
            return 0
        return sum(
            1 for day in context.known if self._covered(context, day, completed) is not False
        )

    def _scan(self, context: _Context) -> None:
        job, link, checkpoint = context.job, context.link, context.checkpoint
        limit = job.options.get("max_posts_per_channel")
        for index in range(checkpoint["interval"], len(context.intervals)):
            interval = context.intervals[index]
            offset_id = checkpoint["offset_id"] if index == checkpoint["interval"] else None
            grouper = PostGrouper()
            done = False
            while not done:
                self._control(job)
                page = self.gateway.fetch_page(
                    context.ref,
                    offset_date=interval.end,
                    offset_id=offset_id or 0,
                    limit=PAGE_SIZE,
                )
                posts: list[LogicalPost] = []
                for message in page:
                    if interval.start is not None and message.date < interval.start:
                        done = True
                        break
                    if message.date >= interval.end or message.is_service:
                        continue
                    posts.extend(grouper.push(message))
                if not page:
                    done = True
                else:
                    offset_id = page[-1].id
                if done:
                    posts.extend(grouper.flush())
                if limit and link.messages_processed + len(posts) >= limit:
                    posts = posts[: max(0, limit - link.messages_processed)]
                    checkpoint["limit_reached"] = True
                    done = True
                with transaction.atomic():
                    self._save_posts(context, posts)
                    # Where to go on from: everything above is done; an album
                    # that is not complete yet is read again.
                    checkpoint["interval"] = index
                    checkpoint["offset_id"] = (
                        grouper.resume_after() if grouper.pending else offset_id
                    )
                    link.checkpoint = dict(checkpoint)
                    link.save(update_fields=["checkpoint", "messages_processed"])
                    self._account_time(job)
                    _save_progress(job)
            if checkpoint["limit_reached"]:
                break
            checkpoint["interval"], checkpoint["offset_id"] = index + 1, None
            done_dates = self._dates_done(context, index + 1)
            with transaction.atomic():
                job.dates_processed += max(0, done_dates - checkpoint["dates_done"])
                checkpoint["dates_done"] = max(done_dates, checkpoint["dates_done"])
                link.checkpoint = dict(checkpoint)
                link.save(update_fields=["checkpoint"])
                job.save(update_fields=["dates_processed"])
        checkpoint["phase"] = "verify"
        link.checkpoint = dict(checkpoint)
        link.save(update_fields=["checkpoint"])

    def _ask(self, context: _Context, posts: list[LogicalPost]) -> dict[int, ai.AiVerdict]:
        """What the language model says about these posts, by message id. A post
        it was not asked about or did not answer is absent, and is then judged
        by the rules: the model failing never fails the search."""
        if self.judge is None:
            return {}
        job = context.job
        room = settings.ADSEARCH_AI_MAX_POSTS_PER_JOB - job.ai_checked - job.ai_failed
        asked = [post for post in posts if post.text.strip()][: max(0, room)]
        name = context.snapshot.get("username") or context.snapshot.get("title") or ""
        found: dict[int, ai.AiVerdict] = {}
        failures = 0
        for start in range(0, len(asked), ai.BATCH):
            chunk = asked[start : start + ai.BATCH]
            if failures >= 2:
                # The service is down: do not wait for it post after post.
                job.ai_failed += len(chunk)
                continue
            try:
                answered = self.judge.judge(
                    str(name), [ai.AiPost(post.primary_id, post.text) for post in chunk]
                )
            except ai.AiUnavailableError:
                failures += 1
                job.ai_failed += len(chunk)
            else:
                found.update(answered)
                job.ai_checked += len(answered)
                job.ai_failed += len(chunk) - len(answered)
            # A request to the model takes time: show that the search is alive.
            self._account_time(job)
            _save_progress(job)
        return found

    def _save_posts(self, context: _Context, posts: list[LogicalPost]) -> None:
        if not posts:
            return
        job, link = context.job, context.link
        existing = set(
            AdScanResult.objects.filter(
                job=job,
                channel_id=link.channel_id,
                telegram_message_id__in=[post.primary_id for post in posts],
            ).values_list("telegram_message_id", flat=True)
        )
        now = timezone.now()
        counts: dict[str, int] = context.checkpoint["date_counts"]
        new: list[AdScanResult] = []
        said = self._ask(context, [post for post in posts if post.primary_id not in existing])
        for post in posts:
            if post.primary_id in existing:
                continue
            matches = match_known_dates(
                post.published_at, context.known, context.tz, job.days_before, job.days_after
            )
            for day, _diff in matches:
                counts[day.isoformat()] = counts.get(day.isoformat(), 0) + 1
            verdict = classify(
                post.content(context.snapshot.get("username")),
                context.config,
                native=bool(job.options.get("native_ads", True)),
                known_date_match=bool(matches),
            )
            link.messages_processed += 1
            job.messages_processed += 1
            classification = verdict.classification
            model = said.get(post.primary_id)
            if model is not None and classification != Classification.AD:
                # An explicit mark found by the rules (erid, «реклама») stands
                # whatever the model says; everything else is the model's call.
                classification = {
                    ai.AD: Classification.AD,
                    ai.NATIVE: Classification.POSSIBLE_AD,
                    ai.NONE: Classification.NOT_AD,
                }[model.kind]
            if classification == Classification.NOT_AD:
                continue  # the text of a post that is not an advertisement is never stored
            judged = model is not None and model.kind != ai.NONE
            new.append(
                AdScanResult(
                    job=job,
                    channel_id=link.channel_id,
                    telegram_message_id=post.primary_id,
                    grouped_id=post.grouped_id,
                    album_message_ids=post.message_ids if len(post.messages) > 1 else [],
                    published_at=post.published_at,
                    text=post.text[:MAX_TEXT],
                    short_description=short_description(post.text, post.media_type),
                    media_type=post.media_type or "",
                    has_image=post.has_image,
                    has_video=post.has_video,
                    views=post.views,
                    post_url=post_url(
                        context.snapshot.get("username"),
                        context.snapshot["telegram_channel_id"],
                        post.primary_id,
                    ),
                    ad_score=verdict.score,
                    signals=verdict.signals,
                    date_matches=[{"day": day.isoformat(), "diff": diff} for day, diff in matches],
                    automatic_classification=classification,
                    ai_verdict=model.kind if model and judged else "",
                    ai_confidence=model.confidence if model and judged else None,
                    ai_advertiser=model.advertiser if model and judged else "",
                    ai_reason=model.reason if model and judged else "",
                    availability=Availability.AVAILABLE,  # just received from Telegram
                    checked_at=now,
                )
            )
            if classification == Classification.AD:
                job.ads_found += 1
            else:
                job.possible_ads_found += 1
        AdScanResult.objects.bulk_create(new)

    # ------------------------------------------------------------------ does it still exist
    def _verify(self, context: _Context) -> None:
        """Ask Telegram again for everything that was found: a deleted post is
        marked, an edited one is judged anew. A network failure is an error of
        the check, never a deletion."""
        job, link, checkpoint = context.job, context.link, context.checkpoint
        while True:
            self._control(job)
            rows = list(
                AdScanResult.objects.filter(
                    job=job, channel_id=link.channel_id, id__gt=checkpoint["verify_after"]
                ).order_by("id")[:VERIFY_BATCH]
            )
            if not rows:
                break
            batch: list[tuple[AdScanResult, list[int]]] = []
            ids: list[int] = []
            for row in rows:  # at most VERIFY_BATCH message ids in one request
                members = list(row.album_message_ids) or [row.telegram_message_id]
                if batch and len(ids) + len(members) > VERIFY_BATCH:
                    break
                batch.append((row, members))
                ids.extend(members)
            now = timezone.now()
            error: Availability | None = None
            found: dict[int, Any] = {}
            try:
                found = self.gateway.get_messages(context.ref, ids)
            except AccessDeniedError:
                error = Availability.ACCESS_ERROR
            except TemporaryError, ChannelNotFoundError:
                error = Availability.CHECK_ERROR
            with transaction.atomic():
                for row, members in batch:
                    row.checked_at = now
                    if error is not None:
                        row.availability = error
                        row.save(update_fields=["checked_at", "availability"])
                        continue
                    alive = [
                        found[one]
                        for one in members
                        if found.get(one) is not None and not found[one].is_service
                    ]
                    if not alive:
                        row.availability = Availability.UNAVAILABLE
                        row.save(update_fields=["checked_at", "availability"])
                        continue
                    row.availability = Availability.AVAILABLE
                    post = LogicalPost(alive)
                    if post.views is not None:
                        row.views = post.views
                    if len(alive) != len(members) or post.text[:MAX_TEXT] != row.text:
                        # Edited, or a part of the album is gone: judge what is
                        # really still published.
                        verdict = classify(
                            post.content(context.snapshot.get("username")),
                            context.config,
                            native=bool(job.options.get("native_ads", True)),
                            known_date_match=bool(row.date_matches),
                        )
                        row.text = post.text[:MAX_TEXT]
                        row.short_description = short_description(post.text, post.media_type)
                        row.ad_score, row.signals = verdict.score, verdict.signals
                        if not row.ai_verdict:
                            # What the model decided is not undone by the rules.
                            row.automatic_classification = verdict.classification
                        row.has_image, row.has_video = post.has_image, post.has_video
                        if len(alive) != len(members):
                            row.album_message_ids = post.message_ids if len(alive) > 1 else []
                    row.save()
                if error is not None:
                    job.errors_count += 1
                checkpoint["verify_after"] = batch[-1][0].pk
                link.checkpoint = dict(checkpoint)
                link.save(update_fields=["checkpoint"])
                recount(job)
                self._account_time(job)
                _save_progress(job)
        checkpoint["phase"] = "outcomes"
        link.checkpoint = dict(checkpoint)
        link.save(update_fields=["checkpoint"])

    # ------------------------------------------------------------------ the known days
    def _finish_channel(self, context: _Context) -> None:
        job, link, checkpoint = context.job, context.link, context.checkpoint
        with transaction.atomic():
            if job.mode in DATE_MODES and context.known:
                completed = (
                    checkpoint["interval"]
                    if checkpoint.get("limit_reached")
                    else len(context.intervals)
                )
                update_date_outcomes(
                    job,
                    link.channel_id,
                    covered={day: self._covered(context, day, completed) for day in context.known},
                    counts=checkpoint["date_counts"],
                )
                job.dates_processed += max(0, len(context.known) - checkpoint["dates_done"])
                checkpoint["dates_done"] = len(context.known)
            checkpoint["phase"] = "done"
            link.checkpoint = dict(checkpoint)
            link.status = JobChannelStatus.DONE
            link.save(update_fields=["checkpoint", "status"])
            job.channels_processed += 1
            recount(job)
            self._account_time(job)
            _save_progress(job)


def update_date_outcomes(
    job: AdScanJob,
    channel_id: UUID,
    *,
    covered: dict[date, bool | None] | None = None,
    counts: dict[str, int] | None = None,
    only_day: date | None = None,
) -> None:
    """Work out, for every known day of the channel, what the stored and still
    available results say."""
    outcomes = AdDateOutcome.objects.filter(job=job, channel_id=channel_id)
    if only_day is not None:
        outcomes = outcomes.filter(day=only_day)
    rows = list(outcomes)
    if not rows:
        return
    stats: dict[str, dict[str, int]] = {}
    for result in AdScanResult.objects.filter(job=job, channel_id=channel_id).exclude(
        date_matches=[]
    ):
        effective = result.effective_classification
        for match in result.date_matches:
            entry = stats.setdefault(match["day"], {"ads": 0, "possible": 0, "errors": 0})
            if result.availability == Availability.AVAILABLE:
                if effective in _AD:
                    entry["ads"] += 1
                elif effective == Classification.POSSIBLE_AD:
                    entry["possible"] += 1
            elif result.availability in (Availability.CHECK_ERROR, Availability.ACCESS_ERROR):
                entry["errors"] += 1
    decided = (
        DateOutcomeStatus.FOUND,
        DateOutcomeStatus.POSSIBLE_MATCH,
        DateOutcomeStatus.NOT_FOUND,
    )
    for outcome in rows:
        entry = stats.get(outcome.day.isoformat(), {"ads": 0, "possible": 0, "errors": 0})
        outcome.ads_found, outcome.possible_ads_found = entry["ads"], entry["possible"]
        if counts is not None:
            outcome.messages_checked = int(counts.get(outcome.day.isoformat(), 0))
        was_covered = covered.get(outcome.day) if covered is not None else outcome.status in decided
        outcome.error_code = ""
        if entry["ads"]:
            outcome.status = DateOutcomeStatus.FOUND
        elif entry["possible"]:
            outcome.status = DateOutcomeStatus.POSSIBLE_MATCH
        elif entry["errors"]:
            outcome.status, outcome.error_code = DateOutcomeStatus.CHECK_ERROR, "check_error"
        elif was_covered:
            outcome.status = DateOutcomeStatus.NOT_FOUND  # only for a day read in full
        else:
            outcome.status = DateOutcomeStatus.NOT_CHECKED
        outcome.save()


def run_piece(job_id: UUID, *, budget_seconds: float = DEFAULT_BUDGET_SECONDS) -> str:
    """Do one piece of a search with the configured gateway."""
    return Runner(get_gateway(), budget_seconds=budget_seconds, judge=ai.get_judge()).run(job_id)


def stale_jobs(older_than: timedelta) -> list[AdScanJob]:
    """Searches the worker seems to have dropped: marked as running, with no
    sign of life for a while."""
    edge: datetime = timezone.now() - older_than
    return list(
        AdScanJob.objects.filter(
            Q(heartbeat_at__lt=edge) | Q(heartbeat_at__isnull=True),
            status__in=[
                JobStatus.RUNNING,
                JobStatus.PAUSE_REQUESTED,
                JobStatus.CANCEL_REQUESTED,
            ],
        )
    )
