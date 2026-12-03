"""The monthly table of days off (owner's request, D052).

* Every employee marks their own days off, and only their own.
* Who reads (`dayoff.read`): an employee — the people of their departments
  (employees and managers alike) and of the projects they take part in; a
  manager — also the managed departments and their projects; whoever stands at
  the top of the company, and the administrator — everybody.

A mark is a note for colleagues: the CRM approves nothing and counts nothing.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from crm.access import services as access
from crm.access.permissions import Scope
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.daysoff.models import DayOff
from crm.identity.models import User
from crm.organization.models import Department, DepartmentManager, DepartmentMembership
from crm.projects.models import Project, ProjectMember

READ = "dayoff.read"
# How far ahead a day off may be marked.
HORIZON_DAYS = 366

DEPARTMENT = "department"
PROJECT = "project"
OTHER = "other"


@dataclass(frozen=True, slots=True)
class Group:
    """One table: a department, a project, or the people who are in neither."""

    kind: str
    id: UUID | None
    name: str
    people: list[User]


@dataclass(frozen=True, slots=True)
class Table:
    first: date
    last: date
    today: date
    groups: list[Group]
    days: dict[UUID, list[date]]


def _user(actor: Actor) -> User:
    if actor.user is None or access.scope_for(actor, READ) is None:
        raise PermissionDeniedError()
    return actor.user


def parse_month(raw: str | None) -> date:
    """`YYYY-MM` → the first day of that month; nothing → the current month."""
    if not raw:
        return timezone.localdate().replace(day=1)
    try:
        year, month = raw.split("-")
        first = date(int(year), int(month), 1)
    except ValueError:
        first = None
    if first is None or len(raw) != 7 or not 2000 <= first.year <= 2100:
        raise DomainError("invalid_month", "The month is written as YYYY-MM.")
    return first


def _by_name(people: dict[UUID, User], leaders: set[UUID]) -> list[User]:
    return sorted(
        people.values(),
        key=lambda one: (one.pk not in leaders, one.display_name.casefold(), one.crm_login),
    )


def _groups(viewer: User, *, company: bool) -> list[Group]:
    active = Q(user__is_active=True, user__deleted_at__isnull=True)
    departments = Department.objects.filter(is_active=True)
    projects = Project.objects.filter(is_active=True)
    if not company:
        departments = departments.filter(
            Q(memberships__user=viewer) | Q(managers__user=viewer)
        ).distinct()
        projects = projects.filter(
            Q(members__user=viewer)
            | Q(owning_department__is_active=True, owning_department__managers__user=viewer)
        ).distinct()
    department_list = sorted(departments, key=lambda one: one.name.casefold())
    project_list = sorted(projects, key=lambda one: one.name.casefold())

    in_department: dict[UUID, dict[UUID, User]] = {one.pk: {} for one in department_list}
    leaders: dict[UUID, set[UUID]] = {one.pk: set() for one in department_list}
    for manager in DepartmentManager.objects.filter(
        active, department_id__in=in_department
    ).select_related("user"):
        in_department[manager.department_id][manager.user_id] = manager.user
        leaders[manager.department_id].add(manager.user_id)
    for membership in DepartmentMembership.objects.filter(
        active, department_id__in=in_department
    ).select_related("user"):
        in_department[membership.department_id][membership.user_id] = membership.user

    in_project: dict[UUID, dict[UUID, User]] = {one.pk: {} for one in project_list}
    for member in ProjectMember.objects.filter(active, project_id__in=in_project).select_related(
        "user"
    ):
        in_project[member.project_id][member.user_id] = member.user

    groups = [
        Group(DEPARTMENT, one.pk, one.name, _by_name(in_department[one.pk], leaders[one.pk]))
        for one in department_list
    ]
    groups += [
        Group(PROJECT, one.pk, one.name, _by_name(in_project[one.pk], set()))
        for one in project_list
    ]
    groups = [group for group in groups if group.people]

    # Somebody who is in no department and no project still has a row of their own.
    listed = {one.pk for group in groups for one in group.people}
    if company:
        rest = User.objects.filter(is_active=True, deleted_at__isnull=True).exclude(pk__in=listed)
    else:
        rest = User.objects.filter(pk=viewer.pk).exclude(pk__in=listed)
    others = {one.pk: one for one in rest}
    if others:
        groups.append(Group(OTHER, None, "", _by_name(others, set())))
    return groups


def table(*, actor: Actor, first: date) -> Table:
    """The days off of one month for everybody the actor may see, by department
    and by project."""
    viewer = _user(actor)
    company = access.has_permission(actor, READ, at_least=Scope.COMPANY)
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    groups = _groups(viewer, company=company)
    people = {one.pk for group in groups for one in group.people}
    days: dict[UUID, list[date]] = {}
    for employee_id, day in DayOff.objects.filter(
        employee_id__in=people, day__range=(first, last)
    ).values_list("employee_id", "day"):
        days.setdefault(employee_id, []).append(day)
    return Table(first=first, last=last, today=timezone.localdate(), groups=groups, days=days)


def mark(*, actor: Actor, day: date, off: bool) -> bool:
    """Put or take away the actor's own day off. Returns whether anything changed."""
    user = _user(actor)
    today = timezone.localdate()
    if day < today:
        raise DomainError("day_off_in_past", "A day that has passed cannot be changed.")
    if day > today + timedelta(days=HORIZON_DAYS):
        raise DomainError("day_off_too_far", "A day off is marked up to a year ahead.")
    with transaction.atomic():
        if off:
            found, changed = DayOff.objects.get_or_create(employee=user, day=day)
        else:
            existing = DayOff.objects.select_for_update().filter(employee=user, day=day).first()
            if existing is None:
                return False
            found, changed = existing, True
        if changed:
            audit.record(
                actor=actor,
                action="dayoff.marked" if off else "dayoff.unmarked",
                entity_type="day_off",
                entity_id=str(found.pk),
                metadata={"day": day.isoformat()},
            )
        if not off:
            found.delete()
    return changed
