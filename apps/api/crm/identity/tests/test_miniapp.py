"""Signing in inside the Telegram Mini App (D063)."""

import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import pytest
from pytest_django.fixtures import Settings as SettingsWrapper
from rest_framework.test import APIClient

from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.conftest import EmployeeFactory
from crm.identity import miniapp, sessions, users
from crm.identity.api import cookies
from crm.identity.auth import ThrottledError
from crm.identity.models import Session
from crm.tasks.tests.test_statistics import freeze_time

pytestmark = pytest.mark.django_db

TOKEN = "42:TEST-TOKEN-NOT-REAL"
NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)
ORIGIN = "http://127.0.0.1:3000"
URL = "/api/v1/auth/telegram-app"


@pytest.fixture(autouse=True)
def bot_token(settings: SettingsWrapper) -> None:
    settings.TELEGRAM_BOT_TOKEN = TOKEN


def init_data(
    telegram_id: int,
    *,
    at: datetime = NOW,
    token: str = TOKEN,
    extra: dict[str, str] | None = None,
) -> str:
    """Launch data signed the way Telegram signs it."""
    fields = {
        "auth_date": str(int(at.timestamp())),
        "query_id": "AAF-test",
        "user": json.dumps({"id": telegram_id, "first_name": "Анна"}, ensure_ascii=False),
        **(extra or {}),
    }
    check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def test_only_fresh_data_signed_by_this_bot_names_a_telegram_account() -> None:
    assert miniapp.telegram_user_id(init_data(777), now=NOW) == 777
    assert miniapp.telegram_user_id(init_data(777), now=NOW + timedelta(minutes=10)) == 777

    assert miniapp.telegram_user_id(init_data(777), now=NOW + timedelta(minutes=11)) is None
    assert miniapp.telegram_user_id(init_data(777, at=NOW + timedelta(hours=1)), now=NOW) is None
    assert miniapp.telegram_user_id(init_data(777, token="43:OTHER-BOT"), now=NOW) is None
    # Anything changed after signing.
    assert miniapp.telegram_user_id(init_data(777).replace("777", "778"), now=NOW) is None
    assert miniapp.telegram_user_id(init_data(777) + "&auth_date=1", now=NOW) is None
    for junk in ("", "hash=abc", "not a query", "a" * 5000, "user=%7B%7D&auth_date=1&hash="):
        assert miniapp.telegram_user_id(junk, now=NOW) is None


def test_a_bot_or_a_nameless_sender_is_nobody() -> None:
    def signed(user: object) -> str:
        fields = {"auth_date": str(int(NOW.timestamp())), "user": json.dumps(user)}
        check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
        secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
        fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        return urlencode(fields)

    for user in ({"id": 5, "is_bot": True}, {"id": "5"}, {"id": True}, {"id": -1}, [5], {}):
        assert miniapp.telegram_user_id(signed(user), now=NOW) is None


def test_without_a_bot_token_nobody_signs_in(settings: SettingsWrapper) -> None:
    settings.TELEGRAM_BOT_TOKEN = ""
    assert miniapp.telegram_user_id(init_data(777, token=""), now=NOW) is None


def test_the_mini_app_opens_a_session(make_employee: EmployeeFactory) -> None:
    anna = make_employee("anna.petrova")
    with freeze_time(NOW):
        login = miniapp.sign_in(
            init_data=init_data(anna.telegram_user_id),
            current=None,
            ip_address="203.0.113.5",
            user_agent="Telegram",
        )
        assert login.session_key is not None
        session = sessions.authenticate(login.session_key)
    assert session is not None
    assert session.user == anna.user
    assert session.challenge is None
    assert "session_key" not in repr(login)
    event = AuditEvent.objects.get(action="auth.login_succeeded")
    assert event.metadata["method"] == "telegram_mini_app"
    assert event.entity_id == str(anna.user.pk)

    # Opening the Mini App again keeps the same session…
    with freeze_time(NOW):
        again = miniapp.sign_in(
            init_data=init_data(anna.telegram_user_id),
            current=session,
            ip_address=None,
            user_agent=None,
        )
    assert (again.session, again.session_key) == (session, None)
    assert Session.objects.count() == 1

    # …but never the session of somebody else on the same phone.
    boris = make_employee("boris.sidorov")
    with freeze_time(NOW):
        other = miniapp.sign_in(
            init_data=init_data(boris.telegram_user_id),
            current=session,
            ip_address=None,
            user_agent=None,
        )
    assert other.session.user == boris.user
    assert other.session_key is not None


def test_who_is_refused(make_employee: EmployeeFactory, admin_actor: Actor) -> None:
    anna = make_employee("anna.petrova")
    with freeze_time(NOW):
        # A Telegram account nobody is bound to.
        with pytest.raises(miniapp.MiniAppNotBoundError):
            miniapp.sign_in(
                init_data=init_data(999_999), current=None, ip_address=None, user_agent=None
            )
        # A deactivated employee.
        users.deactivate_user(actor=admin_actor, user=anna.user)
        with pytest.raises(miniapp.MiniAppNotBoundError):
            miniapp.sign_in(
                init_data=init_data(anna.telegram_user_id),
                current=None,
                ip_address=None,
                user_agent=None,
            )
    assert not Session.objects.exists()
    reasons = AuditEvent.objects.filter(action="auth.login_failed").values_list(
        "metadata__reason", flat=True
    )
    assert set(reasons) == {"mini_app_not_bound"}


def test_forged_data_slows_the_source_down(make_employee: EmployeeFactory) -> None:
    anna = make_employee("anna.petrova")
    forged = init_data(anna.telegram_user_id, token="43:OTHER-BOT")
    with freeze_time(NOW):
        with pytest.raises(ThrottledError):  # noqa: PT012
            for _ in range(30):
                with pytest.raises(miniapp.InvalidInitDataError):
                    miniapp.sign_in(
                        init_data=forged, current=None, ip_address="203.0.113.9", user_agent=None
                    )
        # Even the real data waits now, from that address only.
        with pytest.raises(ThrottledError):
            miniapp.sign_in(
                init_data=init_data(anna.telegram_user_id),
                current=None,
                ip_address="203.0.113.9",
                user_agent=None,
            )
        miniapp.sign_in(
            init_data=init_data(anna.telegram_user_id),
            current=None,
            ip_address="203.0.113.10",
            user_agent=None,
        )
    assert not Session.objects.filter(ip_address="203.0.113.9").exists()


def test_api(make_employee: EmployeeFactory) -> None:
    anna = make_employee("anna.petrova")
    client = APIClient()

    def post(data: str):  # type: ignore[no-untyped-def]
        return client.post(URL, {"init_data": data}, format="json", headers={"Origin": ORIGIN})

    assert post("hash=nonsense").status_code == 401
    assert post("hash=nonsense").json()["error"]["code"] == "invalid_init_data"
    assert client.post(URL, {}, format="json", headers={"Origin": ORIGIN}).status_code == 400

    fresh = init_data(anna.telegram_user_id, at=datetime.now(tz=UTC))
    stranger = post(init_data(999_999, at=datetime.now(tz=UTC)))
    assert stranger.status_code == 403
    assert stranger.json()["error"]["code"] == "telegram_not_bound"
    assert cookies.session_cookie_name() not in stranger.cookies

    answer = post(fresh)
    assert answer.status_code == 204
    assert answer["Cache-Control"] == "no-store"
    cookie = answer.cookies[cookies.session_cookie_name()]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Lax"
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["crm_login"] == "anna.petrova"

    # The second opening sets no new cookie: the session is the same.
    again = post(fresh)
    assert again.status_code == 204
    assert cookies.session_cookie_name() not in again.cookies
    assert Session.objects.count() == 1
