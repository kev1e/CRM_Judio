"""What a search found (D069): the list, the filters, a person's verdict, the days."""

from datetime import date

import pytest

from crm.adsearch import results, services
from crm.adsearch.fake import FakeAdGateway
from crm.adsearch.models import AdDateOutcome, AdScanJob, AdScanResult
from crm.adsearch.results import Filters
from crm.adsearch.tests.test_channels import client_of
from crm.adsearch.tests.test_scan import (  # noqa: F401
    AD,
    NEWS,
    POSSIBLE,
    channel,
    day,
    days_ago,
    run,
    telegram,
)
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.tasks.tests.test_tasks import World, world  # noqa: F401
from crm.tasks.tests.test_tasks_api import call

pytestmark = pytest.mark.django_db


@pytest.fixture
def searched(world: World) -> AdScanJob:  # noqa: F811
    """Two channels read: three advertisements, two possible ones, one deleted."""
    channel(world.olga, "chan_one", 111, days=(day(5), day(9)))
    channel(world.olga, "chan_two", 222, days=(day(5),))
    FakeAdGateway.add_post(111, 1, days_ago(9), NEWS)
    FakeAdGateway.add_post(111, 2, days_ago(5, 10), AD, views=900, media_type="photo")
    FakeAdGateway.add_post(111, 3, days_ago(5, 14), POSSIBLE, views=50)
    FakeAdGateway.add_post(111, 4, days_ago(5, 16), AD + " удалённая")
    FakeAdGateway.add_post(
        222, 1, days_ago(5), "Реклама. Курс по дизайну, ИНН 7701234567", views=10
    )
    FakeAdGateway.add_post(
        222, 2, days_ago(5, 18), "Скидка 20% — успейте заказать", media_type="video"
    )

    def delete_one(number: int) -> None:
        if number == 2:
            FakeAdGateway.delete_post(111, 4)

    FakeAdGateway.on_fetch = delete_one
    return run(world.olga)


def ids(page: results.Page) -> list[tuple[str, int]]:
    return [(one.channel.username, one.telegram_message_id) for one in page.items]


def test_only_what_still_exists_is_listed(world: World, searched: AdScanJob) -> None:  # noqa: F811
    page = results.listing(actor=world.pavel, job_id=searched.pk, filters=Filters(tab="all"))
    assert (page.total, page.ads, page.possible, page.rejected) == (4, 2, 2, 0)
    assert ("chan_one", 4) not in ids(page)  # deleted meanwhile
    ads = results.listing(actor=world.pavel, job_id=searched.pk, filters=Filters())
    assert sorted(ids(ads)) == [("chan_one", 2), ("chan_two", 1)]
    possible = results.listing(
        actor=world.pavel, job_id=searched.pk, filters=Filters(tab="possible")
    )
    assert sorted(ids(possible)) == [("chan_one", 3), ("chan_two", 2)]


def test_filters_and_sorting(world: World, searched: AdScanJob) -> None:  # noqa: F811
    def find(**filters: object) -> list[tuple[str, int]]:
        return ids(
            results.listing(
                actor=world.olga,
                job_id=searched.pk,
                filters=Filters(tab="all", **filters),  # type: ignore[arg-type]
            )
        )

    one = services.channels(world.olga).get(lookup_key="chan_one")
    assert sorted(find(channel_id=one.pk)) == [("chan_one", 2), ("chan_one", 3)]
    assert find(query="дизайн") == [("chan_two", 1)]
    assert sorted(find(query="@CHAN_TWO")) == [("chan_two", 1), ("chan_two", 2)]
    assert find(has_image=True) == [("chan_one", 2)]
    assert find(has_video=True) == [("chan_two", 2)]
    assert sorted(find(min_score=70)) == [("chan_one", 2), ("chan_two", 1)]
    assert len(find(known_day=day(5))) == 4
    assert find(known_day=day(9)) == []
    assert find(published_from=day(4)) == []
    assert len(find(published_to=day(5))) == 4
    # Sorting and pages.
    assert find(sort="views")[0] == ("chan_one", 2)
    assert find(sort="views", descending=False)[-1] == ("chan_one", 2)
    assert find(sort="channel", descending=False)[0][0] == "chan_one"
    assert find(sort="published_at")[0] == ("chan_two", 2)
    assert len(find(limit=3)) == 3
    assert len(find(limit=3, offset=3)) == 1

    for wrong in (Filters(tab="everything"), Filters(sort="luck")):
        with pytest.raises(DomainError) as error:
            results.listing(actor=world.olga, job_id=searched.pk, filters=wrong)
        assert error.value.code == "invalid_ad_filter"


def test_a_persons_verdict(world: World, searched: AdScanJob) -> None:  # noqa: F811
    possible = AdScanResult.objects.get(channel__username="chan_one", telegram_message_id=3)
    advert = AdScanResult.objects.get(channel__username="chan_two", telegram_message_id=1)

    confirmed = results.classify_manually(
        actor=world.pavel, result_id=possible.pk, verdict="manual_ad"
    )
    # The automatic verdict is kept beside the person's.
    assert (confirmed.automatic_classification, confirmed.manual_classification) == (
        "possible_ad",
        "manual_ad",
    )
    assert confirmed.manual_by == world.pavel.user
    searched.refresh_from_db()
    assert (searched.ads_found, searched.possible_ads_found) == (3, 1)

    results.classify_manually(actor=world.olga, result_id=advert.pk, verdict="manual_rejected")
    searched.refresh_from_db()
    assert searched.ads_found == 2
    page = results.listing(actor=world.olga, job_id=searched.pk, filters=Filters())
    assert (page.ads, page.rejected) == (2, 1)
    assert ("chan_two", 1) not in ids(page)
    with_rejected = results.listing(
        actor=world.olga, job_id=searched.pk, filters=Filters(include_rejected=True)
    )
    assert ("chan_two", 1) in ids(with_rejected)
    # The day of the second channel has only a possible advertisement left.
    assert (
        AdDateOutcome.objects.get(job=searched, channel=advert.channel).status == "possible_match"
    )

    # Taken back: everything is as the search left it.
    results.classify_manually(actor=world.olga, result_id=advert.pk, verdict=None)
    results.classify_manually(actor=world.olga, result_id=possible.pk, verdict=None)
    searched.refresh_from_db()
    assert (searched.ads_found, searched.possible_ads_found) == (2, 2)
    assert AdDateOutcome.objects.get(job=searched, channel=advert.channel).status == "found"
    assert AuditEvent.objects.filter(action="adsearch.result_classified").count() == 4

    with pytest.raises(DomainError) as error:
        results.classify_manually(actor=world.olga, result_id=advert.pk, verdict="ad")
    assert error.value.code == "invalid_ad_verdict"
    with pytest.raises(DomainError) as error:
        results.classify_manually(actor=world.olga, result_id=10**9, verdict=None)
    assert error.value.code == "ad_result_not_found"


def test_known_days_without_an_advertisement(world: World, searched: AdScanJob) -> None:  # noqa: F811
    empty = results.date_outcomes(actor=world.olga, job_id=searched.pk)
    assert [(one.channel.username, one.day) for one in empty] == [("chan_one", day(9))]
    every = results.date_outcomes(
        actor=world.olga, job_id=searched.pk, statuses=["found", "not_found", "nonsense"]
    )
    assert {(one.channel.username, one.day, one.status) for one in every} == {
        ("chan_one", day(5), "found"),
        ("chan_one", day(9), "not_found"),
        ("chan_two", day(5), "found"),
    }


def test_who_sees_the_results(world: World, searched: AdScanJob) -> None:  # noqa: F811
    one = AdScanResult.objects.filter(job=searched).first()
    assert one is not None
    for stranger in (world.anna, world.zoya, Actor.system("worker")):
        with pytest.raises(PermissionDeniedError):
            results.listing(actor=stranger, job_id=searched.pk, filters=Filters())
        with pytest.raises(PermissionDeniedError):
            results.detail(actor=stranger, result_id=one.pk)
        with pytest.raises(PermissionDeniedError):
            results.classify_manually(actor=stranger, result_id=one.pk, verdict="manual_ad")
        with pytest.raises(PermissionDeniedError):
            results.date_outcomes(actor=stranger, job_id=searched.pk)
    assert not AdScanResult.objects.exclude(manual_classification="").exists()


def test_api(world: World, searched: AdScanJob) -> None:  # noqa: F811
    olga, anna = client_of(world.olga), client_of(world.anna)
    base = f"/api/v1/ad-search/search/{searched.pk}"
    assert call(anna, "get", f"{base}/results").status_code == 403
    assert call(anna, "get", f"{base}/date-outcomes").status_code == 403

    listed = call(olga, "get", f"{base}/results?tab=all&sort=ad_score&order=desc&limit=2")
    assert listed.status_code == 200
    assert listed["Cache-Control"] == "no-store"
    body = listed.json()
    assert (body["total"], body["ads"], body["possible"], len(body["results"])) == (4, 2, 2, 2)
    first = body["results"][0]
    assert first["post_url"].startswith("https://t.me/chan_")
    assert first["known_dates"] == [{"day": day(5).isoformat(), "diff": 0}]
    assert "text" not in first  # the text comes with the publication itself
    assert call(olga, "get", f"{base}/results?tab=nonsense").status_code == 400
    assert call(olga, "get", f"{base}/results?min_score=500").status_code == 400

    opened = call(olga, "get", f"/api/v1/ad-search/results/{first['id']}")
    assert opened.json()["text"]
    assert {signal["code"] for signal in opened.json()["signals"]} >= {"ad_label"}
    assert call(anna, "get", f"/api/v1/ad-search/results/{first['id']}").status_code == 403

    rejected = call(
        olga,
        "patch",
        f"/api/v1/ad-search/results/{first['id']}",
        {"manual_classification": "manual_rejected"},
    )
    assert rejected.json()["manual_classification"] == "manual_rejected"
    assert rejected.json()["manual_by"] == world.olga.user.display_name  # type: ignore[union-attr]
    refused = call(
        anna, "patch", f"/api/v1/ad-search/results/{first['id']}", {"manual_classification": None}
    )
    assert refused.status_code == 403
    wrong = call(
        olga, "patch", f"/api/v1/ad-search/results/{first['id']}", {"manual_classification": "ad"}
    )
    assert wrong.status_code == 400
    assert call(olga, "get", "/api/v1/ad-search/results/999999999").status_code == 404

    days = call(olga, "get", f"{base}/date-outcomes?status=not_found,found").json()["results"]
    assert {(one["channel"], one["status"]) for one in days} >= {("@chan_one", "not_found")}
    assert date.fromisoformat(days[0]["day"])
    missing = "/api/v1/ad-search/search/00000000-0000-7000-8000-000000000000/results"
    assert call(olga, "get", missing).status_code == 404
