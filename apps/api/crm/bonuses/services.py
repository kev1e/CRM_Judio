"""Bonuses of employees (owner's request, D045).

* Who gives one (`bonus.award`): a manager — to an employee of a department
  they manage; the administrator — to anybody. Nobody gives one to themselves.
* Who reads (`bonus.read`): every employee — their own; a manager — also those
  of the employees of the managed departments; the administrator — all.

A bonus is a record of when and what for. It carries no amount and pays nothing.
"""

from datetime import date
from uuid import UUID

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from crm.access import services as access
from crm.audit import services as audit
from crm.bonuses.models import Bonus
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.identity.models import User

READ = "bonus.read"
AWARD = "bonus.award"
REASON_MAX_LENGTH = 500


def _people(scope: access.DepartmentScope) -> QuerySet[User]:
    """Active employees inside a department scope."""
    people = User.objects.filter(is_active=True, deleted_at__isnull=True)
    if scope.company:
        return people
    return people.filter(
        department_memberships__department_id__in=scope.department_ids,
        department_memberships__department__is_active=True,
    ).distinct()


def visible(actor: Actor) -> QuerySet[Bonus]:
    """Bonuses the actor may read, newest first."""
    if actor.user is None or access.scope_for(actor, READ) is None:
        return Bonus.objects.none()
    bonuses = Bonus.objects.select_related("employee", "awarded_by").filter(
        employee__deleted_at__isnull=True
    )
    scope = access.department_scope(actor, READ)
    if scope.company:
        return bonuses
    reach = Q(employee=actor.user)
    if scope.department_ids:
        reach |= Q(employee__in=_people(scope))
    return bonuses.filter(reach)


def can_award(actor: Actor) -> bool:
    return bool(access.department_scope(actor, AWARD))


def candidates(actor: Actor) -> QuerySet[User]:
    """Employees the actor may give a bonus to: never themselves."""
    scope = access.department_scope(actor, AWARD)
    if actor.user is None or not scope:
        return User.objects.none()
    return _people(scope).exclude(pk=actor.user.pk).order_by("display_name", "crm_login")


def award(*, actor: Actor, employee_id: UUID, awarded_on: date, reason: str) -> Bonus:
    """Record a bonus: who gets it, when and what for."""
    scope = access.require_department_scope(actor, AWARD)
    if actor.user is None:
        raise PermissionDeniedError()
    clean = " ".join(reason.split())
    if not clean or len(clean) > REASON_MAX_LENGTH:
        raise DomainError(
            "invalid_bonus_reason",
            f"Say what the bonus is for, in up to {REASON_MAX_LENGTH} characters.",
        )
    if awarded_on > timezone.localdate():
        raise DomainError("invalid_bonus_date", "The date of a bonus cannot be in the future.")
    if employee_id == actor.user.pk:
        raise DomainError("bonus_to_self", "You cannot give a bonus to yourself.")
    with transaction.atomic():
        employee = _people(scope).filter(pk=employee_id).first()
        if employee is None:
            # Outside the actor's reach and non-existent look the same.
            raise DomainError("employee_not_found", "No such employee.")
        bonus = Bonus.objects.create(
            employee=employee, awarded_on=awarded_on, reason=clean, awarded_by=actor.user
        )
        audit.record(
            actor=actor,
            action="bonus.awarded",
            entity_type="bonus",
            entity_id=str(bonus.pk),
            metadata={"employee_id": str(employee.pk), "awarded_on": awarded_on.isoformat()},
        )
    return bonus
