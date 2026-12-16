"""«Поиск рекламы» (D069): the shared list of channels and known days."""

from datetime import UTC, date, datetime

import pytest
from rest_framework.test import APIClient

from crm.access.permissions import (
    ADMINISTRATOR_GRANTS,
    BASELINE_GRANTS,
    COMPANY_HEAD_GRANTS,
    DEPARTMENT_MANAGER_GRANTS,
    Scope,
)
from crm.adsearch import services
from crm.adsearch.identifiers import (
    IdentifierError,
    normalize_channel,
    post_url,
    split_identifiers,
)
from crm.adsearch.models import AdChannel, AdKnownDate
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.conftest import STRONG_PASSWORD, Employee
from crm.tasks.tests.test_statistics import freeze_time
from crm.tasks.tests.test_tasks import World, world  # noqa: F401
from crm.tasks.tests.test_tasks_api import call, sign_in

pytestmark = pytest.mark.django_db

NOW = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)


def client_of(actor: Actor) -> APIClient:
    assert actor.user is not None
    assert actor.user.telegram_user_id is not None
    return sign_in(
        Employee(
            user=actor.user, password=STRONG_PASSWORD, telegram_user_id=actor.user.telegram_user_id
        )
    )


@pytest.mark.parametrize(
    ("written", "key", "username", "channel_id"),
    [
        ("@Durov_Channel", "durov_channel", "Durov_Channel", None),
        ("durov_channel", "durov_channel", "durov_channel", None),
        ("https://t.me/durov_channel", "durov_channel", "durov_channel", None),
        ("t.me/s/durov_channel/123?single", "durov_channel", "durov_channel", None),
        ("https://telegram.me/durov_channel#x", "durov_channel", "durov_channel", None),
        ("-1001234567890", "id:1234567890", None, 1234567890),
        ("1234567890", "id:1234567890", None, 1234567890),
        ("https://t.me/c/1234567890/55", "id:1234567890", None, 1234567890),
        ("  @durov_channel, ", "durov_channel", "durov_channel", None),
    ],
)
def test_a_channel_is_written_in_many_ways(
    written: str, key: str, username: str | None, channel_id: int | None
) -> None:
    found = normalize_channel(written)
    assert (found.lookup_key, found.username, found.telegram_channel_id) == (
        key,
        username,
        channel_id,
    )


@pytest.mark.parametrize(
    ("written", "code"),
    [
        ("", "empty"),
        ("https://t.me/+AbCdEf123", "invite_link"),
        ("https://t.me/joinchat/AbCdEf", "invite_link"),
        ("https://t.me/addstickers/pack", "invalid_format"),
        ("https://t.me/c/notanumber", "invalid_format"),
        ("https://evil.example/durov_channel", "invalid_format"),
        ("ab", "invalid_format"),
        ("1abcd", "invalid_format"),
        ("x" * 300, "invalid_format"),
        ("-100", "invalid_format"),
    ],
)
def test_what_is_not_a_channel(written: str, code: str) -> None:
    with pytest.raises(IdentifierError) as error:
        normalize_channel(written)
    assert error.value.code == code


def test_links_to_posts_and_pasted_lists() -> None:
    assert post_url("durov_channel", 5, 77) == "https://t.me/durov_channel/77"
    assert post_url(None, 1234567890, 77) == "https://t.me/c/1234567890/77"
    # A username that could break out of the link is never put into it.
    assert post_url("evil/../x", 9, 1) == "https://t.me/c/9/1"
    assert split_identifiers("@one, @two;\n  t.me/three   four\n\n") == [
        "@one",
        "@two",
        "t.me/three",
        "four",
    ]


def test_grants() -> None:
    assert "adsearch.use" not in BASELINE_GRANTS
    assert DEPARTMENT_MANAGER_GRANTS["adsearch.use"] is Scope.MANAGED_DEPARTMENTS
    assert COMPANY_HEAD_GRANTS["adsearch.use"] is Scope.COMPANY
    assert ADMINISTRATOR_GRANTS["adsearch.use"] is Scope.COMPANY


def test_the_list_is_shared_and_has_no_twins(world: World) -> None:  # noqa: F811
    first = services.add_channels(
        actor=world.olga,
        text="@first_channel\nhttps://t.me/second_channel, @FIRST_channel\nt.me/+invite bad!",
    )
    assert [channel.lookup_key for channel in first.added] == ["first_channel", "second_channel"]
    assert first.duplicates == 1
    assert first.invalid == [("t.me/+invite", "invite_link"), ("bad!", "invalid_format")]
    assert AuditEvent.objects.get(action="adsearch.channels_added").metadata == {"count": 2}

    # Another manager sees the same list; what is there already is not added again.
    assert [channel.lookup_key for channel in services.channels(world.pavel)] == [
        "first_channel",
        "second_channel",
    ]
    services.select_channel(actor=world.pavel, channel_id=first.added[0].pk, selected=False)
    again = services.add_channels(actor=world.pavel, text="first_channel @third_channel")
    assert [channel.lookup_key for channel in again.added] == ["third_channel"]
    assert again.duplicates == 1
    # Asked for again: it is ticked for the next search.
    assert AdChannel.objects.get(lookup_key="first_channel").is_selected

    services.remove_channel(actor=world.admin, channel_id=first.added[1].pk)
    assert AdChannel.objects.count() == 2
    with pytest.raises(DomainError) as error:
        services.remove_channel(actor=world.admin, channel_id=first.added[1].pk)
    assert error.value.code == "ad_channel_not_found"


def test_known_days(world: World) -> None:  # noqa: F811
    channel = services.add_channels(actor=world.olga, text="@first_channel").added[0]
    with freeze_time(NOW):
        services.add_dates(
            actor=world.olga,
            channel_id=channel.pk,
            days=[date(2026, 12, 1), date(2026, 11, 5), date(2026, 12, 1)],
        )
        # A day already listed is not listed twice.
        services.add_dates(
            actor=world.pavel, channel_id=channel.pk, days=[date(2026, 12, 1), date(2026, 12, 16)]
        )
        for wrong in ([date(2026, 12, 17)], [date(2012, 1, 1)], []):
            with pytest.raises(DomainError) as error:
                services.add_dates(actor=world.olga, channel_id=channel.pk, days=wrong)
            assert error.value.code == "invalid_ad_dates"
    assert list(channel.known_dates.values_list("day", flat=True)) == [
        date(2026, 11, 5),
        date(2026, 12, 1),
        date(2026, 12, 16),
    ]

    services.remove_date(actor=world.olga, channel_id=channel.pk, day=date(2026, 11, 5))
    with pytest.raises(DomainError) as error:
        services.remove_date(actor=world.olga, channel_id=channel.pk, day=date(2026, 11, 5))
    assert error.value.code == "ad_date_not_found"
    # The days go with their channel.
    services.remove_channel(actor=world.olga, channel_id=channel.pk)
    assert not AdKnownDate.objects.exists()


def test_who_uses_the_section(world: World) -> None:  # noqa: F811
    channel = services.add_channels(actor=world.admin, text="@first_channel").added[0]
    for user in (world.admin, world.olga, world.pavel):
        assert services.can_use(user)
    for stranger in (world.anna, world.zoya, Actor.system("worker")):
        assert not services.can_use(stranger)
        with pytest.raises(PermissionDeniedError):
            services.channels(stranger)
        with pytest.raises(PermissionDeniedError):
            services.add_channels(actor=stranger, text="@second_channel")
        with pytest.raises(PermissionDeniedError):
            services.remove_channel(actor=stranger, channel_id=channel.pk)
        with pytest.raises(PermissionDeniedError):
            services.select_channel(actor=stranger, channel_id=channel.pk, selected=False)
        with pytest.raises(PermissionDeniedError):
            services.add_dates(actor=stranger, channel_id=channel.pk, days=[date(2026, 12, 1)])
        with pytest.raises(PermissionDeniedError):
            services.remove_date(actor=stranger, channel_id=channel.pk, day=date(2026, 12, 1))
    assert AdChannel.objects.count() == 1


def test_api(world: World) -> None:  # noqa: F811
    olga, anna = client_of(world.olga), client_of(world.anna)
    assert call(anna, "get", "/api/v1/ad-search/channels").status_code == 403
    assert (
        call(anna, "post", "/api/v1/ad-search/channels", {"text": "@x_channel"}).status_code == 403
    )

    added = call(
        olga, "post", "/api/v1/ad-search/channels", {"text": "@first_channel -1001234567890 ??"}
    )
    assert added.status_code == 200
    body = added.json()
    assert [one["name"] for one in body["added"]] == ["@first_channel", "-1001234567890"]
    assert body["invalid"] == [{"input": "??", "code": "invalid_format"}]
    assert body["added"][0]["access_status"] == "pending"
    channel_id = body["added"][0]["id"]

    today = datetime.now(tz=UTC).date().isoformat()
    dated = call(olga, "post", f"/api/v1/ad-search/channels/{channel_id}/dates", {"days": [today]})
    assert dated.status_code == 200
    assert dated.json()["known_dates"] == [today]
    assert (
        call(
            olga, "post", f"/api/v1/ad-search/channels/{channel_id}/dates", {"days": []}
        ).status_code
        == 400
    )

    off = call(olga, "patch", f"/api/v1/ad-search/channels/{channel_id}", {"is_selected": False})
    assert off.json()["is_selected"] is False
    listed = call(olga, "get", "/api/v1/ad-search/channels")
    assert listed["Cache-Control"] == "no-store"
    assert [one["known_dates"] for one in listed.json()["results"]] == [[today], []]

    assert (
        call(olga, "delete", f"/api/v1/ad-search/channels/{channel_id}/dates/nonsense").status_code
        == 404
    )
    assert (
        call(olga, "delete", f"/api/v1/ad-search/channels/{channel_id}/dates/{today}").json()[
            "known_dates"
        ]
        == []
    )
    assert call(olga, "delete", f"/api/v1/ad-search/channels/{channel_id}").status_code == 204
    assert call(olga, "delete", f"/api/v1/ad-search/channels/{channel_id}").status_code == 404
