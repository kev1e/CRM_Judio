"""Starting a search and steering it (D069): the snapshot it takes, and the
pause, the continuation and the cancellation a person asks for.

One search at a time for the whole section: the Telegram account is one.
"""

import copy
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from crm.adsearch import ai as ai_judge
from crm.adsearch import flood, gateway
from crm.adsearch.models import (
    ACTIVE_JOB_STATUSES,
    DATE_MODES,
    EXTRA_PERIODS,
    AccessStatus,
    AdChannel,
    AdDateOutcome,
    AdScanJob,
    AdScanJobChannel,
    JobChannelStatus,
    JobStatus,
    ScanMode,
)
from crm.adsearch.rules import RULES
from crm.adsearch.services import _require
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError

MAX_DAYS_AROUND = 30
MAX_POSTS_LIMIT = 1_000_000
_UNREADABLE = (AccessStatus.NOT_FOUND, AccessStatus.UNAVAILABLE, AccessStatus.FORBIDDEN)


@dataclass(frozen=True, slots=True)
class JobRequest:
    mode: str
    days_before: int = 0
    days_after: int = 0
    date_from: date | None = None
    date_to: date | None = None
    extra_period: str | None = None
    native_ads: bool = True
    max_posts_per_channel: int | None = None
    # The whole history of a channel without a limit is asked for knowingly.
    confirm_unlimited: bool = False


def active_job() -> AdScanJob | None:
    return AdScanJob.objects.filter(status__in=ACTIVE_JOB_STATUSES).first()


def latest_job(actor: Actor) -> AdScanJob | None:
    """The search in progress, or the last one: its results are what the section shows."""
    _require(actor)
    return AdScanJob.objects.select_related("created_by").first()


def _enqueue(job_id: UUID, *, countdown: int = 0) -> None:
    from crm.adsearch.tasks import run_job

    transaction.on_commit(lambda: run_job.apply_async(args=(str(job_id),), countdown=countdown))


def _validate(request: JobRequest, today: date) -> tuple[ScanMode, ScanMode | None]:
    try:
        mode = ScanMode(request.mode)
        extra = ScanMode(request.extra_period) if request.extra_period else None
    except ValueError as error:
        raise DomainError("invalid_period", "Unknown search mode.") from error
    if not (
        0 <= request.days_before <= MAX_DAYS_AROUND and 0 <= request.days_after <= MAX_DAYS_AROUND
    ):
        raise DomainError("invalid_period", "Days around a known day: from 0 to 30.")
    if mode == ScanMode.COMBINED and extra not in EXTRA_PERIODS:
        raise DomainError("invalid_period", "Choose the additional period of a combined search.")
    custom = mode == ScanMode.CUSTOM_PERIOD or (
        mode == ScanMode.COMBINED and extra == ScanMode.CUSTOM_PERIOD
    )
    if custom:
        if request.date_from is None or request.date_to is None:
            raise DomainError("invalid_period", "Give the first and the last day.")
        if request.date_to < request.date_from:
            raise DomainError("invalid_period", "The last day is before the first.")
        if request.date_to > today:
            raise DomainError("invalid_period", "A day in the future cannot be searched.")
    limit = request.max_posts_per_channel
    if limit is not None and not 1 <= limit <= MAX_POSTS_LIMIT:
        raise DomainError("invalid_period", "The limit of posts is out of range.")
    whole = mode == ScanMode.FULL_HISTORY or (
        mode == ScanMode.COMBINED and extra == ScanMode.FULL_HISTORY
    )
    if whole and not limit and not request.confirm_unlimited:
        raise DomainError(
            "confirm_unlimited", "The whole history without a limit has to be confirmed."
        )
    return mode, extra if mode == ScanMode.COMBINED else None


def create_job(*, actor: Actor, request: JobRequest) -> AdScanJob:
    """Start a search over the ticked channels. The channels, their known days
    and the settings are copied into the job: what is changed in the list later
    does not touch a search already started."""
    _require(actor)
    assert actor.user is not None  # noqa: S101 - narrowed by _require
    tz_name: str = settings.NOTIFICATION_TIME_ZONE
    today = timezone.now().astimezone(ZoneInfo(tz_name)).date()
    mode, extra = _validate(request, today)
    if not gateway.is_configured():
        raise DomainError("telegram_not_connected", "The Telegram account is not set up.")

    with transaction.atomic():
        if active_job() is not None:
            raise DomainError("job_already_active", "A search is already in progress.")
        channels = [
            channel
            for channel in AdChannel.objects.filter(is_selected=True).prefetch_related(
                "known_dates"
            )
            if channel.access_status not in _UNREADABLE
        ]
        if not channels:
            raise DomainError("no_channels", "Tick at least one channel that can be read.")
        date_mode = mode in DATE_MODES
        known = {channel.pk: [one.day for one in channel.known_dates.all()] for channel in channels}
        if date_mode and not any(known.values()):
            raise DomainError(
                "no_known_dates", "There are no known days. Add some or choose another mode."
            )

        around = mode in (ScanMode.DATE_RANGE, ScanMode.COMBINED)
        custom = ScanMode.CUSTOM_PERIOD in (mode, extra)
        try:
            with transaction.atomic():
                job = AdScanJob.objects.create(
                    created_by=actor.user,
                    mode=mode,
                    status=JobStatus.QUEUED,
                    timezone=tz_name,
                    days_before=request.days_before if around else 0,
                    days_after=request.days_after if around else 0,
                    date_from=request.date_from if custom else None,
                    date_to=request.date_to if custom else None,
                    options={
                        "native_ads": request.native_ads,
                        "max_posts_per_channel": request.max_posts_per_channel,
                        "extra_period": extra.value if extra else None,
                    },
                    classifier_rules=copy.deepcopy(RULES),
                )
        except IntegrityError as error:  # another search was started at the same instant
            raise DomainError("job_already_active", "A search is already in progress.") from error
        total = dates_total = 0
        for channel in channels:
            days = known[channel.pk]
            skipped = date_mode and mode != ScanMode.COMBINED and not days
            AdScanJobChannel.objects.create(
                job=job,
                channel=channel,
                snapshot={
                    "telegram_channel_id": channel.telegram_channel_id,
                    "username": channel.username or None,
                    "title": channel.title,
                    "lookup_key": channel.lookup_key,
                    "input_identifier": channel.input_identifier,
                },
                known_dates=[day.isoformat() for day in days],
                status=JobChannelStatus.SKIPPED if skipped else JobChannelStatus.PENDING,
                error_code="no_known_dates" if skipped else "",
            )
            if skipped:
                continue
            total += 1
            if date_mode:
                dates_total += len(days)
                AdDateOutcome.objects.bulk_create(
                    AdDateOutcome(job=job, channel=channel, day=day) for day in days
                )
        job.channels_total, job.dates_total = total, dates_total
        job.save(update_fields=["channels_total", "dates_total"])
        audit.record(
            actor=actor,
            action="adsearch.job_started",
            entity_type="adsearch_job",
            entity_id=str(job.pk),
            metadata={"mode": mode.value, "channels": total},
        )
        _enqueue(job.pk)
    return job


def transition(*, actor: Actor, job_id: UUID, action: str) -> AdScanJob:
    """A person pauses, continues or cancels a search. A search that is running
    is only *asked*: the worker finishes the page it reads, saves where it
    stands and then changes the state."""
    _require(actor)
    with transaction.atomic():
        job = AdScanJob.objects.select_for_update().filter(pk=job_id).first()
        if job is None:
            raise DomainError("ad_job_not_found", "No such search.")
        status = JobStatus(job.status)
        before = status
        if action == "pause":
            if status == JobStatus.RUNNING:
                job.status = JobStatus.PAUSE_REQUESTED
            elif status in (JobStatus.QUEUED, JobStatus.WAITING_RATE_LIMIT):
                job.status = JobStatus.PAUSED
            elif status not in (JobStatus.PAUSE_REQUESTED, JobStatus.PAUSED):
                raise DomainError("invalid_job_state", "The search cannot be paused now.")
        elif action == "resume":
            if status == JobStatus.PAUSED:
                # Telegram's wait still holds: continuing never gets around it.
                job.status = JobStatus.QUEUED
                _enqueue(job.pk, countdown=flood.remaining())
            elif status == JobStatus.PAUSE_REQUESTED:
                job.status = JobStatus.RUNNING
            elif status not in (
                JobStatus.QUEUED,
                JobStatus.RUNNING,
                JobStatus.WAITING_RATE_LIMIT,
            ):
                raise DomainError("invalid_job_state", "The search cannot be continued now.")
        elif action == "cancel":
            if status in (JobStatus.RUNNING, JobStatus.PAUSE_REQUESTED):
                job.status = JobStatus.CANCEL_REQUESTED
            elif status in (JobStatus.QUEUED, JobStatus.PAUSED, JobStatus.WAITING_RATE_LIMIT):
                job.status = JobStatus.CANCELLED
                job.finished_at = timezone.now()
                job.current_channel = ""
            elif status != JobStatus.CANCEL_REQUESTED:
                raise DomainError("invalid_job_state", "The search is already over.")
        else:
            raise DomainError("invalid_job_state", "Unknown action.")
        if job.status != before:
            job.save()
            audit.record(
                actor=actor,
                action=f"adsearch.job_{action}",
                entity_type="adsearch_job",
                entity_id=str(job.pk),
                metadata={"from": before.value, "to": str(job.status)},
            )
    return job


@dataclass(frozen=True, slots=True)
class Account:
    # Whether the Telegram account is set up on the server at all.
    configured: bool
    # "" or why the last use of the account failed.
    error: str
    # Telegram asked to wait until this moment.
    flood_until: datetime | None
    # Whether a language model judges the posts.
    ai: bool = False


def account(actor: Actor) -> Account:
    _require(actor)
    state = flood.state()
    return Account(
        configured=gateway.is_configured(),
        error=state.account_error,
        flood_until=flood.until(),
        ai=ai_judge.is_configured(),
    )
