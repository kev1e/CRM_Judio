"""What a search found (D069): the list with its filters, a person's own verdict
on a publication, and the known days with their outcome.

Only publications that existed when they were last checked are listed: a
deleted post is never shown as an advertisement that is out there.
"""

from dataclasses import dataclass
from datetime import date
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Case, CharField, Expression, F, OrderBy, Q, QuerySet, Value, When
from django.db.models.functions import Coalesce, Lower

from crm.adsearch import scan
from crm.adsearch.intervals import day_range
from crm.adsearch.models import (
    AdDateOutcome,
    AdScanJob,
    AdScanResult,
    Availability,
    Classification,
    DateOutcomeStatus,
)
from crm.adsearch.services import _require
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError

PAGE_SIZE = 30
MAX_PAGE_SIZE = 100
TABS = ("ads", "possible", "native", "all")
SORTS = ("published_at", "ad_score", "views", "channel")
MANUAL_VERDICTS = (Classification.MANUAL_AD.value, Classification.MANUAL_REJECTED.value)

_EFFECTIVE = Case(
    When(~Q(manual_classification=""), then=F("manual_classification")),
    default=F("automatic_classification"),
    output_field=CharField(),
)
_ADS = Q(effective__in=[Classification.AD, Classification.MANUAL_AD])
_POSSIBLE = Q(effective=Classification.POSSIBLE_AD)
_REJECTED = Q(manual_classification=Classification.MANUAL_REJECTED)
# What the language model called a native integration (D072) and nobody rejected.
_NATIVE = Q(ai_verdict="native") & (_ADS | _POSSIBLE)


@dataclass(frozen=True, slots=True)
class Filters:
    tab: str = "ads"
    query: str = ""
    channel_id: UUID | None = None
    published_from: date | None = None
    published_to: date | None = None
    known_day: date | None = None
    min_score: int | None = None
    has_image: bool | None = None
    has_video: bool | None = None
    include_rejected: bool = False
    sort: str = "published_at"
    descending: bool = True
    offset: int = 0
    limit: int = PAGE_SIZE


@dataclass(frozen=True, slots=True)
class Page:
    items: list[AdScanResult]
    total: int
    ads: int
    possible: int
    rejected: int
    native: int


def _job(job_id: UUID) -> AdScanJob:
    job = AdScanJob.objects.filter(pk=job_id).first()
    if job is None:
        raise DomainError("ad_job_not_found", "No such search.")
    return job


def _available(job: AdScanJob) -> QuerySet[AdScanResult]:
    return AdScanResult.objects.filter(job=job, availability=Availability.AVAILABLE).annotate(
        effective=_EFFECTIVE
    )


def listing(*, actor: Actor, job_id: UUID, filters: Filters) -> Page:
    """A page of what the search found, filtered and sorted on the server."""
    _require(actor)
    if filters.tab not in TABS or filters.sort not in SORTS:
        raise DomainError("invalid_ad_filter", "Unknown tab or sorting.")
    job = _job(job_id)
    base = _available(job)
    ads, possible, rejected, native = (
        base.filter(_ADS).count(),
        base.filter(_POSSIBLE).count(),
        base.filter(_REJECTED).count(),
        base.filter(_NATIVE).count(),
    )

    tab = {"ads": _ADS, "possible": _POSSIBLE, "native": _NATIVE, "all": _ADS | _POSSIBLE}[
        filters.tab
    ]
    found = base.filter(tab | _REJECTED if filters.include_rejected else tab)
    text = filters.query.strip().lstrip("@")
    if text:
        found = found.filter(
            Q(text__icontains=text)
            | Q(channel__username__icontains=text)
            | Q(channel__title__icontains=text)
        )
    if filters.channel_id is not None:
        found = found.filter(channel_id=filters.channel_id)
    tz = ZoneInfo(job.timezone)
    if filters.published_from is not None:
        start, _ = day_range(filters.published_from, filters.published_from, tz)
        found = found.filter(published_at__gte=start)
    if filters.published_to is not None:
        _, end = day_range(filters.published_to, filters.published_to, tz)
        found = found.filter(published_at__lt=end)
    if filters.known_day is not None:
        # One of the known days whose window holds the post.
        found = found.filter(Q(date_matches__contains=[{"day": filters.known_day.isoformat()}]))
    if filters.min_score is not None:
        found = found.filter(ad_score__gte=filters.min_score)
    if filters.has_image is not None:
        found = found.filter(has_image=filters.has_image)
    if filters.has_video is not None:
        found = found.filter(has_video=filters.has_video)

    columns: dict[str, Expression | F] = {
        "published_at": F("published_at"),
        "ad_score": F("ad_score"),
        "views": Coalesce(F("views"), Value(-1)),
        "channel": Lower(Coalesce(F("channel__username"), F("channel__title"), Value(""))),
    }
    order = OrderBy(columns[filters.sort], descending=filters.descending)
    offset = max(0, filters.offset)
    limit = max(1, min(filters.limit, MAX_PAGE_SIZE))
    return Page(
        items=list(
            found.select_related("channel", "manual_by").order_by(order, "-id")[
                offset : offset + limit
            ]
        ),
        total=found.count(),
        ads=ads,
        possible=possible,
        rejected=rejected,
        native=native,
    )


def _result(result_id: int, *, lock: bool = False) -> AdScanResult:
    rows = AdScanResult.objects.select_related("channel", "job", "manual_by")
    if lock:
        rows = AdScanResult.objects.select_for_update()
    result = rows.filter(pk=result_id).first()
    if result is None:
        raise DomainError("ad_result_not_found", "No such publication.")
    return result


def detail(*, actor: Actor, result_id: int) -> AdScanResult:
    _require(actor)
    return _result(result_id)


def classify_manually(*, actor: Actor, result_id: int, verdict: str | None) -> AdScanResult:
    """A person's own verdict: "this is an advertisement" or "this is not".
    It stands beside the automatic one, which is kept, and can be taken back
    (`verdict=None`). The numbers of the search and of the known days follow."""
    _require(actor)
    assert actor.user is not None  # noqa: S101 - narrowed by _require
    if verdict is not None and verdict not in MANUAL_VERDICTS:
        raise DomainError(
            "invalid_ad_verdict", "The verdict is manual_ad, manual_rejected or none."
        )
    with transaction.atomic():
        result = _result(result_id, lock=True)
        before = result.manual_classification
        result.manual_classification = verdict or ""
        result.manual_by = actor.user if verdict else None
        result.save(update_fields=["manual_classification", "manual_by"])
        job = AdScanJob.objects.select_for_update().get(pk=result.job_id)
        scan.recount(job)
        job.save(update_fields=["ads_found", "possible_ads_found"])
        for match in result.date_matches:
            scan.update_date_outcomes(
                job, result.channel_id, only_day=date.fromisoformat(match["day"])
            )
        if before != result.manual_classification:
            audit.record(
                actor=actor,
                action="adsearch.result_classified",
                entity_type="adsearch_result",
                entity_id=str(result.pk),
                metadata={"from": before, "to": result.manual_classification},
            )
    return _result(result_id)


def date_outcomes(
    *, actor: Actor, job_id: UUID, statuses: list[str] | None = None
) -> QuerySet[AdDateOutcome]:
    """The known days of a search with what was found for each; by default
    those with no advertisement found."""
    _require(actor)
    job = _job(job_id)
    wanted = [one for one in (statuses or []) if one in DateOutcomeStatus.values] or [
        DateOutcomeStatus.NOT_FOUND
    ]
    return (
        AdDateOutcome.objects.filter(job=job, status__in=wanted)
        .select_related("channel")
        .order_by("-day", "id")
    )
