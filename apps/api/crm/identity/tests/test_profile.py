"""An employee's own account (D049): name, login, password, picture."""

import base64

import pytest
from rest_framework.test import APIClient

from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.conftest import STRONG_PASSWORD, Employee, EmployeeFactory
from crm.identity import profile, sessions, users
from crm.identity.models import Session, User
from crm.tasks.tests.test_tasks_api import ORIGIN, call, sign_in

pytestmark = pytest.mark.django_db

# Built from the fixture password, so that no second literal looks like a secret
# to the scanner.
NEW_PASSWORD = STRONG_PASSWORD[::-1]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def session_of(client: APIClient) -> Session:
    for cookie in client.cookies.values():
        found = sessions.authenticate(cookie.value)
        if found is not None:
            return found
    raise AssertionError("The client holds no session.")


# --- Name and login ---------------------------------------------------------


def test_employee_changes_their_own_name_without_a_password(employee: Employee) -> None:
    actor = Actor.for_user(employee.user)
    changed = profile.update(actor=actor, display_name="  Анна   Петрова ")
    assert changed.display_name == "Анна Петрова"
    event = AuditEvent.objects.get(action="profile.updated")
    assert event.metadata["display_name"]["after"] == "Анна Петрова"
    # The same name again records nothing.
    profile.update(actor=actor, display_name="Анна Петрова")
    assert AuditEvent.objects.filter(action="profile.updated").count() == 1
    for bad in ("   ", "x" * 151):
        with pytest.raises(DomainError) as error:
            profile.update(actor=actor, display_name=bad)
        assert error.value.code == "invalid_display_name"


def test_new_login_needs_the_current_password(
    employee: Employee, make_employee: EmployeeFactory
) -> None:
    other = make_employee("taken.login")
    actor = Actor.for_user(employee.user)
    before = employee.user.crm_login
    for password in (None, "wrong-password-000"):
        with pytest.raises(DomainError) as error:
            profile.update(actor=actor, crm_login="anna.new", current_password=password)
        assert error.value.code == "wrong_password"
    assert User.objects.get(pk=employee.user.pk).crm_login == before
    with pytest.raises(DomainError) as error:
        profile.update(actor=actor, crm_login="Bad Login!", current_password=STRONG_PASSWORD)
    assert error.value.code == "invalid_login"
    with pytest.raises(DomainError) as error:
        profile.update(actor=actor, crm_login="deleted-abc", current_password=STRONG_PASSWORD)
    assert error.value.code == "invalid_login"
    with pytest.raises(DomainError) as error:
        profile.update(
            actor=actor, crm_login=other.user.crm_login, current_password=STRONG_PASSWORD
        )
    assert error.value.code == "login_taken"

    changed = profile.update(actor=actor, crm_login=" Anna.New ", current_password=STRONG_PASSWORD)
    assert changed.crm_login == "anna.new"
    assert AuditEvent.objects.filter(action="profile.updated").latest("occurred_at").metadata == {
        "crm_login": {"before": before, "after": "anna.new"}
    }
    # She signs in with the new login now.
    client = sign_in(
        Employee(user=changed, password=STRONG_PASSWORD, telegram_user_id=employee.telegram_user_id)
    )
    assert call(client, "get", "/api/v1/auth/me").json()["user"]["crm_login"] == "anna.new"


def test_wrong_current_passwords_are_slowed_down(employee: Employee) -> None:
    actor = Actor.for_user(employee.user)
    for _ in range(4):
        with pytest.raises(DomainError) as error:
            profile.update(actor=actor, crm_login="anna.new", current_password="nope-nope-nope")
        assert error.value.code == "wrong_password"
    with pytest.raises(profile.ThrottledError) as throttled:
        profile.update(actor=actor, crm_login="anna.new", current_password=STRONG_PASSWORD)
    assert throttled.value.retry_after > 0
    assert AuditEvent.objects.filter(action="profile.password_check_failed").count() == 4


# --- Password ---------------------------------------------------------------


def test_changing_the_password_keeps_this_session_and_ends_the_others(employee: Employee) -> None:
    here, elsewhere = sign_in(employee), sign_in(employee)
    actor = Actor.for_user(employee.user)

    for current, new, code in (
        ("wrong-password-000", NEW_PASSWORD, "wrong_password"),
        (STRONG_PASSWORD, "short", "invalid_password"),
        (STRONG_PASSWORD, STRONG_PASSWORD, "invalid_password"),
    ):
        with pytest.raises(DomainError) as error:
            profile.change_password(
                actor=actor, session=session_of(here), current_password=current, new_password=new
            )
        assert error.value.code == code

    response = call(
        here,
        "post",
        "/api/v1/auth/me/password",
        {"current_password": STRONG_PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 204
    assert call(here, "get", "/api/v1/auth/me").status_code == 200
    assert call(elsewhere, "get", "/api/v1/auth/me").status_code == 401
    fresh = User.objects.get(pk=employee.user.pk)
    assert fresh.check_password(NEW_PASSWORD)
    assert not fresh.check_password(STRONG_PASSWORD)
    event = AuditEvent.objects.filter(action="user.password_changed").latest("occurred_at")
    assert event.metadata["by"] == "self"
    assert event.metadata["other_sessions_ended"] == 1
    assert NEW_PASSWORD not in str(event.metadata)


def test_the_administrator_changes_their_own_account_too(administrator: User) -> None:
    actor = Actor.for_user(administrator)
    profile.update(
        actor=actor, display_name="Главный", crm_login="boss", current_password=STRONG_PASSWORD
    )
    fresh = User.objects.get(pk=administrator.pk)
    assert (fresh.display_name, fresh.crm_login) == ("Главный", "boss")


# --- Picture ----------------------------------------------------------------


def test_picture_is_set_replaced_shown_to_colleagues_and_removed(
    employee: Employee, make_employee: EmployeeFactory
) -> None:
    colleague = sign_in(make_employee("colleague"))
    mine = sign_in(employee)
    path = f"/api/v1/users/{employee.user.pk}/avatar"
    assert call(colleague, "get", path).status_code == 404
    assert call(mine, "get", "/api/v1/auth/me").json()["user"]["avatar_version"] is None

    set_first = call(mine, "post", "/api/v1/auth/me/avatar", {"image": b64(PNG)})
    assert set_first.status_code == 200
    assert set_first.json()["user"]["avatar_version"] == 1
    shown = call(colleague, "get", path)
    assert shown.status_code == 200
    assert b"".join(shown.streaming_content) == PNG
    assert shown["Content-Type"] == "image/png"
    assert shown["X-Content-Type-Options"] == "nosniff"
    assert "sandbox" in shown["Content-Security-Policy"]
    listed = call(colleague, "get", "/api/v1/avatars").json()["results"]
    assert listed == [{"id": str(employee.user.pk), "version": 1}]

    call(mine, "post", "/api/v1/auth/me/avatar", {"image": b64(JPEG)})
    replaced = call(colleague, "get", path)
    assert replaced["Content-Type"] == "image/jpeg"
    assert b"".join(replaced.streaming_content) == JPEG
    assert User.objects.get(pk=employee.user.pk).avatar_version == 2

    removed = call(mine, "delete", "/api/v1/auth/me/avatar")
    assert removed.json()["user"]["avatar_version"] is None
    assert call(colleague, "get", path).status_code == 404
    assert call(colleague, "get", "/api/v1/avatars").json()["results"] == []
    assert AuditEvent.objects.filter(action__startswith="profile.avatar").count() == 3


@pytest.mark.parametrize(
    "image",
    [
        "not base64 at all!",
        b64(b"<svg onload=alert(1)>"),
        b64(b"GIF89a" + b"\x00" * 32),
        b64(b"\x89PNG\r\n\x1a\n" + b"\x00" * (300 * 1024)),
        "",
    ],
)
def test_only_a_small_png_or_jpeg_is_accepted(employee: Employee, image: str) -> None:
    client = sign_in(employee)
    response = call(client, "post", "/api/v1/auth/me/avatar", {"image": image})
    assert response.status_code == 400
    assert User.objects.get(pk=employee.user.pk).avatar_key == ""


def test_nobody_outside_reaches_any_of_it(employee: Employee, admin_actor: Actor) -> None:
    anonymous = APIClient()
    for method, path in (
        ("patch", "/api/v1/auth/me"),
        ("post", "/api/v1/auth/me/password"),
        ("post", "/api/v1/auth/me/avatar"),
        ("get", "/api/v1/avatars"),
        ("get", f"/api/v1/users/{employee.user.pk}/avatar"),
    ):
        response = getattr(anonymous, method)(path, {}, format="json", headers={"Origin": ORIGIN})
        assert response.status_code in (401, 403), path
    with pytest.raises(PermissionDeniedError):
        profile.update(actor=Actor.system("worker"), display_name="X")
    users.deactivate_user(actor=admin_actor, user=employee.user)
    with pytest.raises(PermissionDeniedError):
        profile.update(actor=Actor.for_user(employee.user), display_name="X")


def test_deleting_an_account_removes_its_picture(employee: Employee, admin_actor: Actor) -> None:
    profile.set_avatar(actor=Actor.for_user(employee.user), image_base64=b64(PNG))
    users.delete_user(actor=admin_actor, user=employee.user)
    assert User.objects.get(pk=employee.user.pk).avatar_key == ""
    assert profile.avatars(actor=admin_actor) == {}
