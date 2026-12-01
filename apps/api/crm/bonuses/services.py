"""Bonuses of employees (owner's request, D045).

* Who gives one (`bonus.award`): a manager — to an employee of a department
  they manage; the administrator — to anybody. Nobody gives one to themselves.
* Who reads (`bonus.read`): every employee — their own; a manager — also those
  of the employees of the managed departments; the administrator — all.

* A manager reads only the managed departments unless the administrator opened
  every department to them (the built-in `bonus_viewer` role, D046).
* Whoever may give a bonus to the employee may also remove the record.

A bonus is a record: when, what for and how much. The CRM pays nothing itself.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from crm.access import services as access
from crm.access.models import Role
from crm.access.permissions import BONUS_VIEWER_ROLE_KEY, Scope
from crm.audit import services as audit
from crm.bonuses.models import Bonus, Currency
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.identity.models import User

READ = "bonus.read"
AWARD = "bonus.award"
REASON_MAX_LENGTH = 500
MAX_AMOUNT = Decimal("9999999999.99")
CONFIGURE = "role.assign"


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


def award(
    *,
    actor: Actor,
    employee_id: UUID,
    awarded_on: date,
    reason: str,
    amount: Decimal,
    currency: str,
) -> Bonus:
    """Record a bonus: who gets it, when, what for and how much."""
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
    if amount <= 0 or amount > MAX_AMOUNT or amount != amount.quantize(Decimal("0.01")):
        raise DomainError("invalid_bonus_amount", "The size of a bonus is a positive sum of money.")
    if currency not in Currency.values:
        raise DomainError("invalid_bonus_currency", "The currency is a rouble, a dollar or a euro.")
    if employee_id == actor.user.pk:
        raise DomainError("bonus_to_self", "You cannot give a bonus to yourself.")
    with transaction.atomic():
        employee = _people(scope).filter(pk=employee_id).first()
        if employee is None:
            # Outside the actor's reach and non-existent look the same.
            raise DomainError("employee_not_found", "No such employee.")
        bonus = Bonus.objects.create(
            employee=employee,
            awarded_on=awarded_on,
            reason=clean,
            amount=amount,
            currency=currency,
            awarded_by=actor.user,
        )
        audit.record(
            actor=actor,
            action="bonus.awarded",
            entity_type="bonus",
            entity_id=str(bonus.pk),
            metadata={
                "employee_id": str(employee.pk),
                "awarded_on": awarded_on.isoformat(),
                "amount": str(amount),
                "currency": currency,
            },
        )
    return bonus


def removable(actor: Actor) -> QuerySet[Bonus]:
    """Bonuses the actor may remove: those of the people they may give one to."""
    scope = access.department_scope(actor, AWARD)
    if actor.user is None or not scope:
        return Bonus.objects.none()
    if scope.company:
        return visible(actor)
    return visible(actor).filter(employee__in=_people(scope)).exclude(employee=actor.user)


def remove(*, actor: Actor, bonus_id: UUID) -> None:
    """Delete a bonus record for good. The audit log keeps who, when and how much."""
    access.require_department_scope(actor, AWARD)
    with transaction.atomic():
        bonus = Bonus.objects.select_for_update().filter(pk=bonus_id).first()
        if bonus is None or not removable(actor).filter(pk=bonus_id).exists():
            # Outside the actor's reach and non-existent look the same.
            raise DomainError("bonus_not_found", "No such bonus.")
        audit.record(
            actor=actor,
            action="bonus.removed",
            entity_type="bonus",
            entity_id=str(bonus.pk),
            metadata={
                "employee_id": str(bonus.employee_id),
                "awarded_on": bonus.awarded_on.isoformat(),
                "amount": str(bonus.amount) if bonus.amount is not None else None,
                "currency": bonus.currency,
            },
        )
        bonus.delete()


# --- Who reads every department (D046) ---------------------------------------


@dataclass(frozen=True, slots=True)
class Viewer:
    user: User
    sees_all: bool


def can_configure(actor: Actor) -> bool:
    return access.has_permission(actor, CONFIGURE, at_least=Scope.COMPANY)


def _managers() -> QuerySet[User]:
    return (
        User.objects.filter(
            is_active=True,
            deleted_at__isnull=True,
            managed_departments__department__is_active=True,
        )
        .distinct()
        .order_by("display_name", "crm_login")
    )


def viewers(*, actor: Actor) -> list[Viewer]:
    """Every manager and whether every department's bonuses are open to them."""
    access.require_permission(actor, CONFIGURE, at_least=Scope.COMPANY)
    holders = set(
        Role.objects.get(key=BONUS_VIEWER_ROLE_KEY, is_system=True).user_links.values_list(
            "user_id", flat=True
        )
    )
    return [Viewer(user=user, sees_all=user.pk in holders) for user in _managers()]


def set_sees_all(*, actor: Actor, user_id: UUID, sees_all: bool) -> Viewer:
    """Open the bonuses of every department to a manager, or close them again.
    The administrator's decision; recorded as giving or taking the built-in role."""
    access.require_permission(actor, CONFIGURE, at_least=Scope.COMPANY)
    with transaction.atomic():
        manager = _managers().filter(pk=user_id).first()
        if manager is None:
            raise DomainError("manager_not_found", "No such manager.")
        role = Role.objects.get(key=BONUS_VIEWER_ROLE_KEY, is_system=True)
        if sees_all:
            access.assign_role(actor=actor, user=manager, role=role)
        else:
            access.revoke_role(actor=actor, user=manager, role=role)
    return Viewer(user=manager, sees_all=sees_all)
