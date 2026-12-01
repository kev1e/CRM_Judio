"""Bonuses of employees (D045): who gives them and who reads them."""

from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from crm.access.permissions import (
    ADMINISTRATOR_GRANTS,
    BASELINE_GRANTS,
    DEPARTMENT_MANAGER_GRANTS,
    Scope,
)
from crm.audit.models import AuditEvent
from crm.bonuses import services
from crm.bonuses.models import Bonus
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.conftest import STRONG_PASSWORD, Employee
from crm.identity import users
from crm.tasks.tests.test_tasks import World, uid, world  # noqa: F401
from crm.tasks.tests.test_tasks_api import call, sign_in

pytestmark = pytest.mark.django_db

# World: Sales — manager Olga, employees Anna and Boris. Support — manager Pavel,
# employees Vera and Zoya (read-only superuser).

DAY = date(2026, 11, 20)


def give(by: Actor, to: Actor, reason: str = "За запуск сайта") -> Bonus:
    return services.award(actor=by, employee_id=uid(to), awarded_on=DAY, reason=reason)


def seen_by(actor: Actor) -> set[str]:
    return {bonus.employee.crm_login for bonus in services.visible(actor)}


def client_of(actor: Actor) -> APIClient:
    assert actor.user is not None
    assert actor.user.telegram_user_id is not None
    return sign_in(
        Employee(
            user=actor.user, password=STRONG_PASSWORD, telegram_user_id=actor.user.telegram_user_id
        )
    )


def test_grants() -> None:
    assert BASELINE_GRANTS["bonus.read"] is Scope.OWN
    assert "bonus.award" not in BASELINE_GRANTS
    for code in ("bonus.read", "bonus.award"):
        assert DEPARTMENT_MANAGER_GRANTS[code] is Scope.MANAGED_DEPARTMENTS
        assert ADMINISTRATOR_GRANTS[code] is Scope.COMPANY


def test_manager_gives_a_bonus_to_an_employee_of_a_managed_department(world: World) -> None:  # noqa: F811
    bonus = give(world.olga, world.anna, "  За   запуск сайта ")
    assert bonus.reason == "За запуск сайта"
    assert bonus.awarded_on == DAY
    assert bonus.awarded_by == world.olga.user
    event = AuditEvent.objects.get(action="bonus.awarded")
    assert event.entity_id == str(bonus.pk)
    assert event.metadata["employee_id"] == str(uid(world.anna))
    assert "reason" not in event.metadata


def test_who_may_not_give_a_bonus(world: World) -> None:  # noqa: F811
    for actor in (world.anna, world.zoya, world.vera):  # employees, the read-only superuser
        with pytest.raises(PermissionDeniedError):
            give(actor, world.boris)
    # Another department's employee does not exist for a manager.
    with pytest.raises(DomainError) as error:
        give(world.olga, world.vera)
    assert error.value.code == "employee_not_found"
    for actor in (world.olga, world.admin):
        with pytest.raises(DomainError) as error:
            give(actor, actor)
        assert error.value.code == "bonus_to_self"
    with pytest.raises(DomainError) as error:
        give(world.olga, world.anna, "   ")
    assert error.value.code == "invalid_bonus_reason"
    with pytest.raises(DomainError) as error:
        services.award(
            actor=world.olga,
            employee_id=uid(world.anna),
            awarded_on=timezone.localdate() + timedelta(days=1),
            reason="Заранее",
        )
    assert error.value.code == "invalid_bonus_date"
    assert world.boris.user is not None
    users.deactivate_user(actor=world.admin, user=world.boris.user)
    with pytest.raises(DomainError) as error:
        give(world.olga, world.boris)
    assert error.value.code == "employee_not_found"
    assert not Bonus.objects.exists()


def test_who_reads_which_bonuses(world: World) -> None:  # noqa: F811
    give(world.olga, world.anna)
    give(world.admin, world.boris)
    give(world.pavel, world.vera)
    give(world.admin, world.olga)

    assert seen_by(world.anna) == {"anna"}  # only her own
    assert seen_by(world.boris) == {"boris"}
    assert seen_by(world.olga) == {"anna", "boris", "olga"}  # Sales and her own
    assert seen_by(world.pavel) == {"vera"}
    assert seen_by(world.zoya) == set()  # reading every task is not reading bonuses
    assert seen_by(world.admin) == {"anna", "boris", "vera", "olga"}
    assert seen_by(Actor.system("worker")) == set()

    assert {user.crm_login for user in services.candidates(world.olga)} == {"anna", "boris"}
    assert not services.candidates(world.anna).exists()
    assert not services.can_award(world.anna)
    assert services.can_award(world.olga)


def test_api(world: World) -> None:  # noqa: F811
    olga, anna = client_of(world.olga), client_of(world.anna)
    payload = {"employee_id": str(uid(world.anna)), "awarded_on": "2026-11-20", "reason": "За сайт"}
    assert call(anna, "post", "/api/v1/bonuses", payload).status_code == 403
    created = call(olga, "post", "/api/v1/bonuses", payload)
    assert created.status_code == 201
    assert created.json()["employee"]["id"] == str(uid(world.anna))
    assert created.json()["awarded_on"] == "2026-11-20"
    refused = call(
        olga, "post", "/api/v1/bonuses", {**payload, "employee_id": str(uid(world.vera))}
    )
    assert refused.status_code == 404
    assert refused.json()["error"]["code"] == "employee_not_found"

    mine = call(anna, "get", "/api/v1/bonuses").json()
    assert [row["reason"] for row in mine["results"]] == ["За сайт"]
    assert mine["can_award"] is False
    assert mine["candidates"] == []
    hers = call(olga, "get", "/api/v1/bonuses").json()
    assert hers["can_award"] is True
    assert len(hers["candidates"]) == 2
    assert call(client_of(world.boris), "get", "/api/v1/bonuses").json()["results"] == []
    assert APIClient().get("/api/v1/bonuses").status_code in (401, 403)
