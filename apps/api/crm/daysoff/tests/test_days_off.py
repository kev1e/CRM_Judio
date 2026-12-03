"""The monthly table of days off (D052): who reads whom, who marks what."""

from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from crm.access.permissions import (
    ADMINISTRATOR_GRANTS,
    BASELINE_GRANTS,
    COMPANY_HEAD_GRANTS,
    Scope,
)
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.conftest import STRONG_PASSWORD, Employee, EmployeeFactory
from crm.daysoff import services
from crm.daysoff.models import DayOff
from crm.identity import users
from crm.identity.models import User
from crm.organization import services as org
from crm.projects import services as projects
from crm.tasks.tests.test_tasks import World, uid, world  # noqa: F401
from crm.tasks.tests.test_tasks_api import call, sign_in

pytestmark = pytest.mark.django_db

# World: Sales — manager Olga, employees Anna and Boris. Support — manager Pavel,
# employees Vera and Zoya.


def this_month() -> date:
    return timezone.localdate().replace(day=1)


def seen_by(actor: Actor) -> dict[str, set[str]]:
    """Table name → logins of the people in it."""
    found = services.table(actor=actor, first=this_month())
    return {
        group.name or group.kind: {one.crm_login for one in group.people} for group in found.groups
    }


def client_of(actor: Actor) -> APIClient:
    assert actor.user is not None
    assert actor.user.telegram_user_id is not None
    return sign_in(
        Employee(
            user=actor.user, password=STRONG_PASSWORD, telegram_user_id=actor.user.telegram_user_id
        )
    )


def test_grants() -> None:
    assert BASELINE_GRANTS["dayoff.read"] is Scope.OWN
    assert COMPANY_HEAD_GRANTS["dayoff.read"] is Scope.COMPANY
    assert ADMINISTRATOR_GRANTS["dayoff.read"] is Scope.COMPANY


def test_employee_sees_the_own_department_with_its_manager(world: World) -> None:  # noqa: F811
    assert seen_by(world.anna) == {"Продажи": {"olga", "anna", "boris"}}
    assert seen_by(world.olga) == {"Продажи": {"olga", "anna", "boris"}}
    assert seen_by(world.vera) == {"Поддержка": {"pavel", "vera", "zoya"}}


def test_the_manager_stands_first(world: World) -> None:  # noqa: F811
    found = services.table(actor=world.anna, first=this_month())
    assert found.groups[0].people[0].crm_login == "olga"


def test_participants_of_a_project_see_each_other(world: World) -> None:  # noqa: F811
    project = projects.create_project(actor=world.admin, name="Сайт", department_id=world.sales.pk)
    for actor, department in ((world.anna, world.sales), (world.vera, world.support)):
        projects.add_participant(
            actor=world.admin,
            project_id=project.pk,
            user_id=uid(actor),
            department_id=department.pk,
        )

    assert seen_by(world.vera) == {
        "Поддержка": {"pavel", "vera", "zoya"},
        "Сайт": {"anna", "vera"},
    }
    assert seen_by(world.anna)["Сайт"] == {"anna", "vera"}
    # The manager of the department that runs the project sees it too…
    assert seen_by(world.olga)["Сайт"] == {"anna", "vera"}
    # …and people who have nothing to do with it do not.
    assert "Сайт" not in seen_by(world.boris)
    assert "Сайт" not in seen_by(world.pavel)

    projects.set_project_active(actor=world.admin, project_id=project.pk, active=False)
    assert "Сайт" not in seen_by(world.vera)


def test_the_top_of_the_company_and_the_administrator_see_everybody(
    world: World,  # noqa: F811
    make_employee: EmployeeFactory,
) -> None:
    head = Actor.for_user(make_employee("dima.head").user)
    assert seen_by(head) == {"other": {"dima.head"}}

    org.set_company_head(actor=world.admin, user_id=uid(head))
    head = Actor.for_user(User.objects.get(pk=uid(head)))
    everybody = seen_by(head)
    assert everybody["Продажи"] == {"olga", "anna", "boris"}
    assert everybody["Поддержка"] == {"pavel", "vera", "zoya"}
    assert "dima.head" in everybody["other"]
    assert seen_by(world.admin).keys() == everybody.keys()


def test_gone_people_and_closed_departments_are_not_shown(world: World) -> None:  # noqa: F811
    users.deactivate_user(actor=world.admin, user=User.objects.get(pk=uid(world.boris)))
    assert seen_by(world.anna) == {"Продажи": {"olga", "anna"}}


def test_everybody_marks_only_the_own_days(world: World) -> None:  # noqa: F811
    today = timezone.localdate()
    assert services.mark(actor=world.anna, day=today, off=True)
    assert not services.mark(actor=world.anna, day=today, off=True)  # already there
    event = AuditEvent.objects.get(action="dayoff.marked")
    assert event.actor_id == uid(world.anna)
    assert event.metadata == {"day": today.isoformat()}

    found = services.table(actor=world.boris, first=today.replace(day=1))
    assert found.days == {uid(world.anna): [today]}
    # Somebody of another department does not get it.
    assert services.table(actor=world.vera, first=today.replace(day=1)).days == {}

    assert services.mark(actor=world.anna, day=today, off=False)
    assert not services.mark(actor=world.anna, day=today, off=False)
    assert AuditEvent.objects.filter(action="dayoff.unmarked").count() == 1
    assert not DayOff.objects.exists()


def test_past_and_far_days_cannot_be_changed(world: World) -> None:  # noqa: F811
    today = timezone.localdate()
    with pytest.raises(DomainError) as error:
        services.mark(actor=world.anna, day=today - timedelta(days=1), off=True)
    assert error.value.code == "day_off_in_past"
    with pytest.raises(DomainError) as error:
        services.mark(actor=world.anna, day=today + timedelta(days=400), off=True)
    assert error.value.code == "day_off_too_far"
    assert not DayOff.objects.exists()


def test_a_deactivated_account_reads_and_marks_nothing(world: World) -> None:  # noqa: F811
    users.deactivate_user(actor=world.admin, user=User.objects.get(pk=uid(world.boris)))
    gone = Actor.for_user(User.objects.get(pk=uid(world.boris)))
    with pytest.raises(PermissionDeniedError):
        services.table(actor=gone, first=this_month())
    with pytest.raises(PermissionDeniedError):
        services.mark(actor=gone, day=timezone.localdate(), off=True)


def test_month_is_parsed_strictly() -> None:
    assert services.parse_month("2026-12") == date(2026, 12, 1)
    assert services.parse_month(None) == this_month()
    for wrong in ("2026-13", "26-12", "2026-1", "abc", "2026-12-01", "1999-01"):
        with pytest.raises(DomainError) as error:
            services.parse_month(wrong)
        assert error.value.code == "invalid_month"


def test_api_table_and_mark(world: World) -> None:  # noqa: F811
    today = timezone.localdate()
    anna = client_of(world.anna)

    marked = call(anna, "post", "/api/v1/days-off", {"day": today.isoformat(), "off": True})
    assert marked.status_code == 200
    assert marked.json() == {"day": today.isoformat(), "off": True}

    table = call(client_of(world.boris), "get", "/api/v1/days-off")
    assert table.status_code == 200
    assert table["Cache-Control"] == "no-store"
    body = table.json()
    assert body["month"] == today.strftime("%Y-%m")
    assert body["me"] == str(uid(world.boris))
    assert body["today"] == today.isoformat()
    [sales] = body["groups"]
    assert (sales["kind"], sales["name"]) == ("department", "Продажи")
    assert {one["name"]: one["days"] for one in sales["people"]}[
        world.anna.user.display_name  # type: ignore[union-attr]
    ] == [today.isoformat()]

    other_month = call(anna, "get", "/api/v1/days-off?month=2030-02")
    assert other_month.json()["last"] == "2030-02-28"
    assert call(anna, "get", "/api/v1/days-off?month=nope").status_code == 400
    past = call(anna, "post", "/api/v1/days-off", {"day": "2020-01-01", "off": True})
    assert past.status_code == 400
    assert past.json()["error"]["code"] == "day_off_in_past"
    assert call(APIClient(), "get", "/api/v1/days-off").status_code in (401, 403)
