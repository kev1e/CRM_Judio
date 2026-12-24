"""The search of «Поиск рекламы» (D069) on a made-up in-memory Telegram.

Carried over from the Ads Parser Mini App's engine tests. Every channel and
every post here is invented.
"""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from pytest_django.fixtures import Settings as SettingsWrapper

from crm.adsearch import flood, jobs, scan, services
from crm.adsearch.fake import FakeAdGateway
from crm.adsearch.gateway import (
    AccessDeniedError,
    NotConfiguredError,
    SessionInvalidError,
    TemporaryError,
)
from crm.adsearch.jobs import JobRequest
from crm.adsearch.models import (
    AdChannel,
    AdDateOutcome,
    AdScanJob,
    AdScanJobChannel,
    AdScanResult,
    AdSearchState,
)
from crm.adsearch.tasks import watchdog
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.tasks.tests.test_tasks import World, world  # noqa: F401

pytestmark = pytest.mark.django_db

AD = "Реклама. ООО «Тест», ИНН 7701234567. Лучший сервис"
POSSIBLE = "Успейте купить билеты со скидкой"
NEWS = "Обычная новость дня без коммерции"
MSK = ZoneInfo("Europe/Moscow")


def days_ago(count: int, hour: int = 12) -> datetime:
    local = (datetime.now(tz=MSK) - timedelta(days=count)).replace(
        hour=hour, minute=0, second=0, microsecond=0
    )
    return local.astimezone(UTC)


def day(count: int) -> date:
    return days_ago(count).astimezone(MSK).date()


@pytest.fixture(autouse=True)
def telegram(settings: SettingsWrapper) -> Iterator[type[FakeAdGateway]]:
    settings.ADSEARCH_GATEWAY = "crm.adsearch.fake.FakeAdGateway"
    settings.ADSEARCH_TELEGRAM_API_ID = 1
    settings.ADSEARCH_TELEGRAM_API_HASH = "hash"
    settings.ADSEARCH_TELEGRAM_SESSION = "session"
    settings.NOTIFICATION_TIME_ZONE = "Europe/Moscow"
    FakeAdGateway.clear()
    try:
        yield FakeAdGateway
    finally:
        FakeAdGateway.clear()


def channel(
    actor: Actor, username: str = "chan_one", channel_id: int = 111, days: tuple[date, ...] = ()
) -> AdChannel:
    if username.lower() not in FakeAdGateway.channels:
        FakeAdGateway.add_channel(username, channel_id)
    added = services.add_channels(actor=actor, text=f"@{username}").added[0]
    if days:
        services.add_dates(actor=actor, channel_id=added.pk, days=list(days))
    return added


def start(actor: Actor, **request: object) -> AdScanJob:
    return jobs.create_job(actor=actor, request=JobRequest(**{"mode": "exact_date", **request}))  # type: ignore[arg-type]


def run(actor: Actor, **request: object) -> AdScanJob:
    job = start(actor, **request)
    scan.run_piece(job.pk)
    job.refresh_from_db()
    return job


def found(job: AdScanJob) -> list[tuple[int, str, str]]:
    return [
        (row.telegram_message_id, row.automatic_classification, row.availability)
        for row in AdScanResult.objects.filter(job=job).order_by("telegram_message_id")
    ]


def test_exact_date_reads_only_the_known_days(world: World) -> None:  # noqa: F811
    one = channel(world.olga, days=(day(5),))
    FakeAdGateway.add_post(111, 10, days_ago(6), AD)
    FakeAdGateway.add_post(111, 11, days_ago(5), AD)
    FakeAdGateway.add_post(111, 12, days_ago(5, 15), NEWS)
    FakeAdGateway.add_post(111, 13, days_ago(4), AD)

    job = run(world.olga)

    assert job.status == "completed"
    assert (job.channels_total, job.channels_processed, job.dates_total, job.dates_processed) == (
        1,
        1,
        1,
        1,
    )
    assert (job.messages_processed, job.ads_found, job.possible_ads_found) == (2, 1, 0)
    assert found(job) == [(11, "ad", "available")]
    result = AdScanResult.objects.get(job=job)
    assert result.post_url == "https://t.me/chan_one/11"
    assert result.date_matches == [{"day": day(5).isoformat(), "diff": 0}]
    # The text of a post that is not an advertisement is never kept.
    assert not AdScanResult.objects.filter(text__contains="новость").exists()
    assert AdDateOutcome.objects.get(job=job).status == "found"
    # The channel is now known to Telegram by its number and title.
    one.refresh_from_db()
    assert (one.telegram_channel_id, one.access_status, one.is_public) == (111, "ok", True)
    assert AuditEvent.objects.filter(action="adsearch.job_started").count() == 1


def test_date_range_and_days_without_an_advertisement(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(10), day(20)))
    FakeAdGateway.add_post(111, 5, days_ago(30), AD)
    FakeAdGateway.add_post(111, 6, days_ago(11), POSSIBLE)

    job = run(world.olga, mode="date_range", days_before=1, days_after=1)

    assert found(job) == [(6, "possible_ad", "available")]
    assert {one.day: one.status for one in AdDateOutcome.objects.filter(job=job)} == {
        day(10): "possible_match",
        day(20): "not_found",
    }
    assert AdScanResult.objects.get(job=job).date_matches == [
        {"day": day(10).isoformat(), "diff": -1}
    ]


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("last_30_days", [3]),
        ("last_90_days", [2, 3]),
        ("last_year", [1, 2, 3]),
        ("full_history", [0, 1, 2, 3]),
    ],
)
def test_period_modes(world: World, mode: str, expected: list[int]) -> None:  # noqa: F811
    channel(world.olga)
    for message_id, age in enumerate((500, 200, 60, 3)):
        FakeAdGateway.add_post(111, message_id + 1, days_ago(age), AD)
    job = run(world.olga, mode=mode, confirm_unlimited=True)
    assert [row[0] - 1 for row in found(job)] == expected


def test_custom_period_and_what_is_refused(world: World) -> None:  # noqa: F811
    channel(world.olga)
    FakeAdGateway.add_post(111, 1, days_ago(15), AD)
    FakeAdGateway.add_post(111, 2, days_ago(8), AD)
    wrong: list[dict[str, object]] = [
        {"mode": "custom_period"},
        {"mode": "custom_period", "date_from": day(5), "date_to": day(9)},
        {"mode": "custom_period", "date_from": day(5), "date_to": day(-2)},
        {"mode": "combined"},
        {"mode": "nonsense"},
        {"mode": "date_range", "days_before": 31},
        {"mode": "exact_date"},  # no known days at all
    ]
    for request in wrong:
        with pytest.raises(DomainError):
            start(world.olga, **request)
    with pytest.raises(DomainError) as error:
        start(world.olga, mode="full_history")
    assert error.value.code == "confirm_unlimited"
    assert not AdScanJob.objects.exists()

    job = run(world.olga, mode="custom_period", date_from=day(10), date_to=day(6))
    assert found(job) == [(2, "ad", "available")]


def test_combined_reads_no_post_twice(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(5),))
    for message_id, age in enumerate((20, 6, 5, 4, 1), start=1):
        FakeAdGateway.add_post(111, message_id, days_ago(age), AD)
    job = run(world.olga, mode="combined", days_before=1, days_after=1, extra_period="last_30_days")
    assert job.messages_processed == 5
    assert [row[0] for row in found(job)] == [1, 2, 3, 4, 5]


def test_an_album_is_one_publication(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(3),))
    when = days_ago(3)
    FakeAdGateway.add_post(111, 20, when, "", grouped_id=900, media_type="photo")
    FakeAdGateway.add_post(111, 21, when, AD, grouped_id=900, media_type="photo")
    FakeAdGateway.add_post(111, 22, when, "", grouped_id=900, media_type="video")
    job = run(world.olga)
    result = AdScanResult.objects.get(job=job)
    assert (result.telegram_message_id, result.album_message_ids) == (20, [20, 21, 22])
    assert (result.media_type, result.has_image, result.has_video) == ("album", True, True)
    assert job.messages_processed == 1


def test_an_album_split_between_pages_is_not_doubled(
    world: World,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(scan, "PAGE_SIZE", 2)
    channel(world.olga, days=(day(3),))
    when = days_ago(3)
    for message_id in (30, 31, 32):
        FakeAdGateway.add_post(111, message_id, when, AD if message_id == 30 else "", grouped_id=7)
    FakeAdGateway.add_post(111, 33, when, POSSIBLE)
    job = run(world.olga)
    assert [(row[0], row[1]) for row in found(job)] == [(30, "ad"), (33, "possible_ad")]
    assert job.messages_processed == 2


def test_deleted_and_edited_posts(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(3),))
    when = days_ago(3)
    FakeAdGateway.add_post(111, 40, when, AD)
    FakeAdGateway.add_post(111, 41, when, AD)
    FakeAdGateway.add_post(111, 42, when, AD, grouped_id=5)
    FakeAdGateway.add_post(111, 43, when, "", grouped_id=5)

    def meanwhile(number: int) -> None:
        if number == 2:  # after the posts were read, somebody deletes and edits
            FakeAdGateway.delete_post(111, 40)
            FakeAdGateway.posts[111] = [
                m if m.id != 41 else type(m)(id=41, date=m.date, text=NEWS)
                for m in FakeAdGateway.posts[111]
            ]
            FakeAdGateway.delete_post(111, 43)

    FakeAdGateway.on_fetch = meanwhile
    job = run(world.olga)
    assert found(job) == [
        (40, "ad", "unavailable"),
        (41, "not_ad", "available"),
        (42, "ad", "available"),
    ]
    assert AdScanResult.objects.get(telegram_message_id=42).album_message_ids == []
    # Only what still exists and is still an advertisement is counted.
    assert job.ads_found == 1


def test_a_network_failure_is_not_a_deletion(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(3),))
    FakeAdGateway.add_post(111, 50, days_ago(3), AD)
    FakeAdGateway.fail_get[111] = TemporaryError("network")
    job = run(world.olga)
    assert found(job) == [(50, "ad", "check_error")]
    assert job.status == "completed_with_errors"
    assert AdDateOutcome.objects.get(job=job).status == "check_error"


def test_a_channel_that_cannot_be_read_does_not_stop_the_others(world: World) -> None:  # noqa: F811
    channel(world.olga, "chan_one", 111, days=(day(3),))
    channel(world.olga, "chan_two", 222, days=(day(3),))
    services.add_channels(actor=world.olga, text="@no_such_channel")
    services.add_dates(
        actor=world.olga,
        channel_id=AdChannel.objects.get(lookup_key="no_such_channel").pk,
        days=[day(3)],
    )
    FakeAdGateway.add_channel("closed_one", 333, public=False)
    services.add_channels(actor=world.olga, text="-100333")
    FakeAdGateway.fail_fetch[111] = AccessDeniedError("private")
    FakeAdGateway.add_post(222, 60, days_ago(3), AD)

    job = run(world.olga, mode="last_30_days")

    assert job.status == "completed_with_errors"
    assert (job.channels_total, job.channels_processed, job.errors_count) == (4, 4, 3)
    assert found(job) == [(60, "ad", "available")]
    assert {
        link.snapshot["lookup_key"]: (link.status, link.error_code)
        for link in AdScanJobChannel.objects.filter(job=job)
    } == {
        "chan_one": ("error", "access_error"),
        "chan_two": ("done", ""),
        "no_such_channel": ("error", "not_found"),
        "id:333": ("error", "forbidden"),
    }
    # What Telegram said stays on the channel; it is not offered to the next search.
    assert AdChannel.objects.get(lookup_key="no_such_channel").access_status == "not_found"
    assert AdChannel.objects.get(lookup_key="id:333").access_status == "forbidden"


def test_channels_without_known_days_are_skipped_in_a_date_search(world: World) -> None:  # noqa: F811
    channel(world.olga, "chan_one", 111, days=(day(3),))
    channel(world.olga, "chan_two", 222)
    FakeAdGateway.add_post(222, 70, days_ago(3), AD)
    job = run(world.olga)
    assert job.channels_total == 1
    assert (
        AdScanJobChannel.objects.get(job=job, snapshot__lookup_key="chan_two").error_code
        == "no_known_dates"
    )
    assert found(job) == []


def test_one_search_at_a_time(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(3),))
    first = start(world.olga)
    with pytest.raises(DomainError) as error:
        start(world.pavel)
    assert error.value.code == "job_already_active"
    scan.run_piece(first.pk)
    # Over: the next one may start, and a finished one cannot be steered.
    second = start(world.pavel)
    assert second.created_by == world.pavel.user
    with pytest.raises(DomainError) as error:
        jobs.transition(actor=world.olga, job_id=first.pk, action="pause")
    assert error.value.code == "invalid_job_state"


def test_pause_continue_and_cancel_keep_the_place(
    world: World,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(scan, "PAGE_SIZE", 2)
    channel(world.olga)
    for message_id in range(1, 9):
        FakeAdGateway.add_post(111, message_id, days_ago(2, hour=message_id), AD)
    job = start(world.olga, mode="last_30_days")

    def pause_after_two(number: int) -> None:
        if number == 2:
            jobs.transition(actor=world.pavel, job_id=job.pk, action="pause")

    FakeAdGateway.on_fetch = pause_after_two
    assert scan.run_piece(job.pk) == "paused"
    job.refresh_from_db()
    assert job.messages_processed == 4
    assert len(found(job)) == 4

    # Paused: nothing runs until somebody continues.
    assert scan.run_piece(job.pk) == "paused"
    FakeAdGateway.on_fetch = None
    jobs.transition(actor=world.olga, job_id=job.pk, action="resume")
    assert scan.run_piece(job.pk) == "completed"
    job.refresh_from_db()
    # Every post once: nothing read or saved twice.
    assert job.messages_processed == 8
    assert [row[0] for row in found(job)] == list(range(1, 9))

    again = start(world.olga, mode="last_30_days")
    FakeAdGateway.fetch_calls.clear()

    def cancel_at_once(number: int) -> None:
        if number == 1:
            jobs.transition(actor=world.olga, job_id=again.pk, action="cancel")

    FakeAdGateway.on_fetch = cancel_at_once
    assert scan.run_piece(again.pk) == "cancelled"
    again.refresh_from_db()
    assert again.finished_at is not None
    assert set(
        AuditEvent.objects.filter(entity_id=str(job.pk)).values_list("action", flat=True)
    ) >= {
        "adsearch.job_pause",
        "adsearch.job_resume",
    }


def test_a_long_search_goes_on_piece_by_piece(
    world: World,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(scan, "PAGE_SIZE", 2)
    channel(world.olga)
    for message_id in range(1, 7):
        FakeAdGateway.add_post(111, message_id, days_ago(2, hour=message_id), AD)
    job = start(world.olga, mode="last_30_days")
    # No time at all for this piece: it stops at the first safe point…
    assert scan.run_piece(job.pk, budget_seconds=0) == "queued"
    # …and the next piece finishes the work.
    assert scan.run_piece(job.pk) == "completed"
    assert [row[0] for row in found(job)] == [1, 2, 3, 4, 5, 6]


def test_telegrams_wait_is_obeyed(world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(scan, "PAGE_SIZE", 2)
    channel(world.olga)
    for message_id in range(1, 7):
        FakeAdGateway.add_post(111, message_id, days_ago(2, hour=message_id), AD)
    FakeAdGateway.flood_after_fetches = 1
    FakeAdGateway.flood_seconds = 3600
    job = start(world.olga, mode="last_30_days")

    assert scan.run_piece(job.pk) == "waiting_rate_limit"
    job.refresh_from_db()
    assert job.rate_limit_until is not None
    assert flood.remaining() > 3000
    # Nothing gets around the wait: not a new piece, not a pause and a continuation.
    assert scan.run_piece(job.pk) == "waiting_rate_limit"
    jobs.transition(actor=world.olga, job_id=job.pk, action="pause")
    jobs.transition(actor=world.olga, job_id=job.pk, action="resume")
    assert scan.run_piece(job.pk) == "waiting_rate_limit"
    assert len(FakeAdGateway.fetch_calls) == 2

    # The wait is over.
    AdSearchState.objects.update(flood_until=None)
    assert scan.run_piece(job.pk) == "completed"
    assert [row[0] for row in found(job)] == [1, 2, 3, 4, 5, 6]


def test_a_limit_of_posts_leaves_unread_days_unjudged(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(2), day(9)))
    FakeAdGateway.add_post(111, 1, days_ago(9), NEWS)
    FakeAdGateway.add_post(111, 2, days_ago(2), NEWS)
    job = run(world.olga, max_posts_per_channel=1)
    assert job.messages_processed == 1
    assert {one.day: one.status for one in AdDateOutcome.objects.filter(job=job)} == {
        # Never "not found" for a day that was not read to the end.
        day(2): "not_checked",
        day(9): "not_checked",
    }


def test_without_the_telegram_account(world: World, settings: SettingsWrapper) -> None:  # noqa: F811
    channel(world.olga, days=(day(3),))
    settings.ADSEARCH_TELEGRAM_SESSION = ""
    with pytest.raises(DomainError) as error:
        start(world.olga)
    assert error.value.code == "telegram_not_connected"
    assert jobs.account(world.olga).configured is False

    settings.ADSEARCH_TELEGRAM_SESSION = "session"
    for failure, code in (
        (SessionInvalidError("revoked"), "session_invalid"),
        (NotConfiguredError("no"), "not_configured"),
    ):
        FakeAdGateway.fail_open = failure
        job = run(world.olga)
        assert (job.status, job.error_code) == ("failed", code)
        assert jobs.account(world.olga).error == code
    # The next good search clears the mark.
    FakeAdGateway.fail_open = None
    assert run(world.olga).status == "completed"
    assert jobs.account(world.olga).error == ""


def test_a_dropped_search_is_picked_up(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(3),))
    FakeAdGateway.add_post(111, 80, days_ago(3), AD)
    job = start(world.olga)
    stale = datetime.now(tz=UTC) - timedelta(minutes=10)
    # The worker died in the middle: "running", but silent for ten minutes.
    AdScanJob.objects.filter(pk=job.pk).update(status="running", heartbeat_at=stale)
    assert scan.run_piece(job.pk) == "running"  # a second delivery takes nothing
    assert watchdog() == 1
    job.refresh_from_db()
    assert job.status == "queued"
    assert scan.run_piece(job.pk) == "completed"

    # A pause or a cancellation asked for while nobody was listening is carried out.
    for asked, becomes in (("pause_requested", "paused"), ("cancel_requested", "cancelled")):
        AdScanJob.objects.filter(pk=job.pk).update(status=asked, heartbeat_at=stale)
        assert watchdog() == 0
        job.refresh_from_db()
        assert job.status == becomes
    # A search with a fresh sign of life is left alone.
    AdScanJob.objects.filter(pk=job.pk).update(status="running", heartbeat_at=datetime.now(tz=UTC))
    assert watchdog() == 0


def test_who_starts_and_steers_a_search(world: World) -> None:  # noqa: F811
    channel(world.olga, days=(day(3),))
    for stranger in (world.anna, world.zoya, Actor.system("worker")):
        with pytest.raises(PermissionDeniedError):
            start(stranger)
        with pytest.raises(PermissionDeniedError):
            jobs.latest_job(stranger)
        with pytest.raises(PermissionDeniedError):
            jobs.account(stranger)
    job = start(world.olga)
    for stranger in (world.anna, world.zoya):
        with pytest.raises(PermissionDeniedError):
            jobs.transition(actor=stranger, job_id=job.pk, action="cancel")
    # The list is shared: another manager may stop what a colleague started.
    assert jobs.transition(actor=world.pavel, job_id=job.pk, action="cancel").status == "cancelled"
    assert jobs.latest_job(world.admin) == job


def test_api(world: World) -> None:  # noqa: F811
    from crm.adsearch.tests.test_channels import client_of
    from crm.tasks.tests.test_tasks_api import call

    channel(world.olga, days=(day(3),))
    FakeAdGateway.add_post(111, 90, days_ago(3), AD)
    olga, anna = client_of(world.olga), client_of(world.anna)
    assert call(anna, "get", "/api/v1/ad-search/search").status_code == 403
    assert call(anna, "post", "/api/v1/ad-search/search", {"mode": "exact_date"}).status_code == 403

    before = call(olga, "get", "/api/v1/ad-search/search")
    assert before["Cache-Control"] == "no-store"
    assert before.json() == {
        "account": {"configured": True, "error": "", "flood_until": None, "ai": False},
        "job": None,
    }
    assert (
        call(olga, "post", "/api/v1/ad-search/search", {"mode": "nonsense"}).json()["error"]["code"]
        == "invalid_period"
    )

    started = call(olga, "post", "/api/v1/ad-search/search", {"mode": "exact_date"})
    assert started.status_code == 201
    job_id = started.json()["id"]
    assert started.json()["status"] == "queued"
    again = call(olga, "post", "/api/v1/ad-search/search", {"mode": "exact_date"})
    assert (again.status_code, again.json()["error"]["code"]) == (400, "job_already_active")
    assert call(anna, "post", f"/api/v1/ad-search/search/{job_id}/cancel").status_code == 403

    paused = call(olga, "post", f"/api/v1/ad-search/search/{job_id}/pause")
    assert paused.json()["status"] == "paused"
    assert call(olga, "post", f"/api/v1/ad-search/search/{job_id}/nonsense").status_code == 400
    call(olga, "post", f"/api/v1/ad-search/search/{job_id}/resume")
    scan.run_piece(AdScanJob.objects.get().pk)

    body = call(olga, "get", "/api/v1/ad-search/search").json()["job"]
    assert (body["status"], body["ads_found"], body["channels_processed"]) == ("completed", 1, 1)
    assert body["started_by"] == world.olga.user.display_name  # type: ignore[union-attr]
    assert body["channel_errors"] == []
    missing = "/api/v1/ad-search/search/00000000-0000-7000-8000-000000000000/pause"
    assert call(olga, "post", missing).status_code == 404
