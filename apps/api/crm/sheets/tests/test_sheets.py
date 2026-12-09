"""The «Таблицы» section (D060): who reads it, who fills it, what a link may be."""

import pytest
from rest_framework.test import APIClient

from crm.access.permissions import (
    ADMINISTRATOR_GRANTS,
    BASELINE_GRANTS,
    COMPANY_HEAD_GRANTS,
    DEPARTMENT_MANAGER_GRANTS,
    Scope,
)
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.conftest import STRONG_PASSWORD, Employee, EmployeeFactory
from crm.identity.models import User
from crm.organization import services as org
from crm.sheets import services
from crm.sheets.models import Sheet
from crm.tasks.tests.test_tasks import World, uid, world  # noqa: F401
from crm.tasks.tests.test_tasks_api import call, sign_in

pytestmark = pytest.mark.django_db

# A made-up spreadsheet address of the right shape.
LINK = "https://docs.google.com/spreadsheets/d/" + "a1B2" * 11 + "/edit?gid=101#gid=101"


def client_of(actor: Actor) -> APIClient:
    assert actor.user is not None
    assert actor.user.telegram_user_id is not None
    return sign_in(
        Employee(
            user=actor.user, password=STRONG_PASSWORD, telegram_user_id=actor.user.telegram_user_id
        )
    )


def test_grants() -> None:
    for code in ("sheet.read", "sheet.manage"):
        assert code not in BASELINE_GRANTS
        assert DEPARTMENT_MANAGER_GRANTS[code] is Scope.MANAGED_DEPARTMENTS
        assert COMPANY_HEAD_GRANTS[code] is Scope.COMPANY
        assert ADMINISTRATOR_GRANTS[code] is Scope.COMPANY


def test_the_administrator_fills_the_section(world: World) -> None:  # noqa: F811
    sheet = services.add(actor=world.admin, name="  Сводная   таблица ", url=f" {LINK} ")
    assert (sheet.name, sheet.url) == ("Сводная таблица", LINK)
    assert AuditEvent.objects.get(action="sheet.added").metadata == {"name": "Сводная таблица"}

    with pytest.raises(DomainError) as error:
        services.add(actor=world.admin, name="сводная таблица", url=LINK)
    assert error.value.code == "sheet_name_taken"
    with pytest.raises(DomainError) as error:
        services.add(actor=world.admin, name="  ", url=LINK)
    assert error.value.code == "invalid_sheet_name"

    services.remove(actor=world.admin, sheet_id=sheet.pk)
    assert not Sheet.objects.exists()
    assert AuditEvent.objects.filter(action="sheet.removed").count() == 1
    with pytest.raises(DomainError) as error:
        services.remove(actor=world.admin, sheet_id=sheet.pk)
    assert error.value.code == "sheet_not_found"


@pytest.mark.parametrize(
    "wrong",
    [
        "http://docs.google.com/spreadsheets/d/" + "a" * 44 + "/edit",
        "https://docs.google.com.evil.example/spreadsheets/d/" + "a" * 44,
        "https://evil.example/spreadsheets/d/" + "a" * 44,
        "https://docs.google.com/document/d/" + "a" * 44,
        "https://docs.google.com/spreadsheets/d/short",
        "https://user@docs.google.com/spreadsheets/d/" + "a" * 44,
        "https://docs.google.com/spreadsheets/d/" + "a" * 44 + "/edit?x=<script>",
        "javascript:alert(1)",
        "",
        "https://docs.google.com/spreadsheets/d/" + "a" * 600,
    ],
)
def test_only_a_google_spreadsheet_can_be_listed(world: World, wrong: str) -> None:  # noqa: F811
    with pytest.raises(DomainError) as error:
        services.add(actor=world.admin, name="Таблица", url=wrong)
    assert error.value.code == "invalid_sheet_url"
    assert not Sheet.objects.exists()


def test_who_reads_the_section(world: World, make_employee: EmployeeFactory) -> None:  # noqa: F811
    services.add(actor=world.admin, name="Сводная", url=LINK)
    head = Actor.for_user(make_employee("dima.head").user)
    with pytest.raises(PermissionDeniedError):
        services.visible(head)
    org.set_company_head(actor=world.admin, user_id=uid(head))
    head = Actor.for_user(User.objects.get(pk=uid(head)))

    for reader in (world.admin, world.olga, world.pavel, head):
        assert [sheet.name for sheet in services.visible(reader)] == ["Сводная"]
    # An ordinary employee, the read-only superuser and a system actor do not.
    for stranger in (world.anna, world.zoya, Actor.system("worker")):
        assert not services.can_read(stranger)
        with pytest.raises(PermissionDeniedError):
            services.visible(stranger)
    # Managers, the head and the administrator add; an ordinary employee does not.
    for stranger in (world.anna, world.zoya):
        assert not services.can_manage(stranger)
        with pytest.raises(PermissionDeniedError):
            services.add(actor=stranger, name="Своя", url=LINK)
        with pytest.raises(PermissionDeniedError):
            services.remove(actor=stranger, sheet_id=Sheet.objects.get().pk)
    olgas = services.add(actor=world.olga, name="Таблица Ольги", url=LINK)
    heads = services.add(actor=head, name="Таблица руководителя", url=LINK)
    assert AuditEvent.objects.filter(action="sheet.added").count() == 3

    # Everybody removes what they added themselves; the administrator — anything.
    with pytest.raises(PermissionDeniedError):
        services.remove(actor=world.pavel, sheet_id=olgas.pk)
    with pytest.raises(PermissionDeniedError):
        services.remove(actor=head, sheet_id=olgas.pk)
    with pytest.raises(PermissionDeniedError):
        services.remove(actor=world.olga, sheet_id=heads.pk)
    assert services.can_remove(world.olga, olgas)
    assert not services.can_remove(world.pavel, olgas)
    services.remove(actor=world.olga, sheet_id=olgas.pk)
    services.remove(actor=world.admin, sheet_id=heads.pk)
    assert [sheet.name for sheet in Sheet.objects.all()] == ["Сводная"]


def test_api(world: World) -> None:  # noqa: F811
    assert world.olga.user is not None
    olga, pavel, anna = client_of(world.olga), client_of(world.pavel), client_of(world.anna)

    created = call(olga, "post", "/api/v1/sheets", {"name": "Сводная", "url": LINK})
    assert created.status_code == 201
    assert created.json() == {
        "id": created.json()["id"],
        "name": "Сводная",
        "url": LINK,
        "added_by": world.olga.user.display_name,
        "can_remove": True,
    }
    refused = call(olga, "post", "/api/v1/sheets", {"name": "Сайт", "url": "https://evil.example"})
    assert refused.status_code == 400
    assert refused.json()["error"]["code"] == "invalid_sheet_url"

    listed = call(pavel, "get", "/api/v1/sheets")
    assert listed.status_code == 200
    assert listed["Cache-Control"] == "no-store"
    assert listed.json() == {
        "results": [{**created.json(), "can_remove": False}],
        "can_manage": True,
    }
    path = f"/api/v1/sheets/{created.json()['id']}"
    assert call(pavel, "delete", path).status_code == 403

    assert call(anna, "get", "/api/v1/sheets").status_code == 403
    assert call(anna, "post", "/api/v1/sheets", {"name": "X", "url": LINK}).status_code == 403
    assert call(APIClient(), "get", "/api/v1/sheets").status_code in (401, 403)

    assert call(olga, "delete", path).status_code == 204
    assert call(pavel, "get", "/api/v1/sheets").json()["results"] == []
