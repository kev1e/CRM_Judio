"""Departments, memberships and managers (S2; Q01, Q08, D018).

* Belonging to a department and managing it are separate facts.
* An employee may belong to any number of departments; as soon as they belong to
  one, exactly one membership is the primary one. The first membership becomes
  primary; afterwards only an administrator action moves it.
* Managing a department is what gives a manager's permissions their reach
  (`MANAGED_DEPARTMENTS`). The built-in `department_manager` role follows the
  fact: it is held exactly while the user manages at least one department.

Changing who manages what, and everything else about a department, is
`department.manage` (administrator). Who belongs to a department is
`department.members.manage`: the administrator everywhere, a manager in the
departments they manage (D055). When an employee who already has a department
is put into one more, the managers of their other departments are told.
Every change bumps the permission version of the people it affects and is
audited in the same transaction.
"""

from dataclasses import dataclass
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from crm.access import services as access
from crm.access.permissions import (
    BONUS_VIEWER_ROLE_KEY,
    COMPANY_HEAD_ROLE_KEY,
    DEPARTMENT_MANAGER_ROLE_KEY,
    Scope,
)
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError
from crm.identity.models import User
from crm.organization.models import (
    CompanyCoHead,
    CompanyHead,
    Department,
    DepartmentManager,
    DepartmentMembership,
)

_MANAGE = "department.manage"
_MEMBERS = "department.members.manage"


def _require_manage(actor: Actor) -> None:
    access.require_permission(actor, _MANAGE, at_least=Scope.COMPANY)


def _clean_name(raw: str) -> str:
    name = " ".join(raw.split())
    if not name:
        raise DomainError("invalid_department_name", "The department name must not be empty.")
    if len(name) > 150:
        raise DomainError("invalid_department_name", "The department name is too long.")
    return name


def _active_user(user_id: UUID) -> User:
    user = User.objects.select_for_update().filter(pk=user_id).first()
    if user is None:
        raise DomainError("user_not_found", "No such employee.")
    if not user.is_active:
        raise DomainError("user_inactive", "The account is deactivated.")
    return user


def _open_department(department_id: UUID) -> Department:
    department = Department.objects.select_for_update().filter(pk=department_id).first()
    if department is None:
        raise DomainError("department_not_found", "No such department.")
    if not department.is_active:
        raise DomainError("department_closed", "The department is closed.")
    return department


# --- Reading ----------------------------------------------------------------


def visible_departments(*, actor: Actor) -> QuerySet[Department]:
    """Departments the actor may see: all of them, or the managed ones."""
    scope = access.require_department_scope(actor, "department.read")
    departments = Department.objects.order_by("name")
    if scope.company:
        return departments
    return departments.filter(pk__in=scope.department_ids)


def can_edit_members(actor: Actor, department_id: UUID) -> bool:
    return access.department_scope(actor, _MEMBERS).covers(department_id)


def member_candidates(*, actor: Actor) -> QuerySet[User]:
    """Whom somebody who fills a department may add: every active employee,
    names only. (Everybody sees those names in the structure anyway, D044.)"""
    access.require_department_scope(actor, _MEMBERS)
    return User.objects.filter(is_active=True, deleted_at__isnull=True).order_by(
        "display_name", "crm_login"
    )


# --- Departments ------------------------------------------------------------


def create_department(*, actor: Actor, name: str) -> Department:
    _require_manage(actor)
    clean = _clean_name(name)
    try:
        with transaction.atomic():
            department = Department.objects.create(name=clean)
            audit.record(
                actor=actor,
                action="department.created",
                entity_type="department",
                entity_id=str(department.pk),
                metadata={"name": clean},
            )
    except IntegrityError as exc:
        raise DomainError(
            "department_name_taken", "A department with this name already exists."
        ) from exc
    return department


def rename_department(*, actor: Actor, department_id: UUID, name: str) -> Department:
    _require_manage(actor)
    clean = _clean_name(name)
    try:
        with transaction.atomic():
            department = Department.objects.select_for_update().filter(pk=department_id).first()
            if department is None:
                raise DomainError("department_not_found", "No such department.")
            if department.name != clean:
                before = department.name
                department.name = clean
                department.save(update_fields=["name"])
                audit.record(
                    actor=actor,
                    action="department.renamed",
                    entity_type="department",
                    entity_id=str(department.pk),
                    metadata={"before": before, "after": clean},
                )
    except IntegrityError as exc:
        raise DomainError(
            "department_name_taken", "A department with this name already exists."
        ) from exc
    return department


def set_department_active(*, actor: Actor, department_id: UUID, active: bool) -> Department:
    """Close or reopen a department.

    A closed department gives its managers no reach. It cannot be closed while it
    is somebody's primary department: an administrator moves those people first,
    nothing is reassigned silently.
    """
    _require_manage(actor)
    with transaction.atomic():
        department = Department.objects.select_for_update().filter(pk=department_id).first()
        if department is None:
            raise DomainError("department_not_found", "No such department.")
        if department.is_active == active:
            return department
        if (
            not active
            and department.memberships.filter(is_primary=True, user__is_active=True).exists()
        ):
            raise DomainError(
                "department_is_primary",
                "The department is the primary one for some employees; move them first.",
            )
        department.is_active = active
        department.save(update_fields=["is_active"])
        access.bump_permissions_version(department.managers.values_list("user_id", flat=True))
        audit.record(
            actor=actor,
            action="department.reopened" if active else "department.closed",
            entity_type="department",
            entity_id=str(department.pk),
        )
    return department


# --- Memberships ------------------------------------------------------------


def add_member(*, actor: Actor, department_id: UUID, user_id: UUID) -> DepartmentMembership:
    """Put an employee into a department. Their first department becomes primary.
    The managers of the departments the employee is already in are told (D055)."""
    access.require_in_department(actor, _MEMBERS, department_id)
    with transaction.atomic():
        department = _open_department(department_id)
        user = _active_user(user_id)
        existing = DepartmentMembership.objects.filter(user=user, department=department).first()
        if existing is not None:
            return existing
        is_first = not DepartmentMembership.objects.filter(user=user).exists()
        membership = DepartmentMembership.objects.create(
            user=user, department=department, is_primary=is_first
        )
        access.bump_permissions_version([user.pk])
        audit.record(
            actor=actor,
            action="department.member_added",
            entity_type="user",
            entity_id=str(user.pk),
            metadata={"department_id": str(department.pk), "is_primary": is_first},
        )
        if not is_first:
            from crm.notifications import services as notifications

            notifications.employee_shared(employee=user, department=department, actor=actor)
    return membership


def remove_member(*, actor: Actor, department_id: UUID, user_id: UUID) -> bool:
    """Take an employee out of a department. Returns False if they were not in it.

    The primary department cannot be left while other memberships exist: choose
    another primary one first (Q01: never picked automatically).
    """
    access.require_in_department(actor, _MEMBERS, department_id)
    with transaction.atomic():
        User.objects.select_for_update().filter(pk=user_id).first()
        membership = DepartmentMembership.objects.filter(
            user_id=user_id, department_id=department_id
        ).first()
        if membership is None:
            return False
        if (
            membership.is_primary
            and DepartmentMembership.objects.filter(user_id=user_id)
            .exclude(pk=membership.pk)
            .exists()
        ):
            raise DomainError(
                "primary_department_required",
                "Choose another primary department for the employee first.",
            )
        membership.delete()
        access.bump_permissions_version([user_id])
        audit.record(
            actor=actor,
            action="department.member_removed",
            entity_type="user",
            entity_id=str(user_id),
            metadata={"department_id": str(department_id)},
        )
    return True


def set_primary_department(*, actor: Actor, user_id: UUID, department_id: UUID) -> None:
    """Make one of the employee's departments the primary one (Q01: administrator only)."""
    _require_manage(actor)
    with transaction.atomic():
        user = _active_user(user_id)
        _open_department(department_id)
        target = DepartmentMembership.objects.filter(user=user, department_id=department_id).first()
        if target is None:
            raise DomainError("not_a_member", "The employee does not belong to this department.")
        if target.is_primary:
            return
        previous = DepartmentMembership.objects.filter(user=user, is_primary=True).first()
        if previous is not None:
            previous.is_primary = False
            previous.save(update_fields=["is_primary"])
        target.is_primary = True
        target.save(update_fields=["is_primary"])
        access.bump_permissions_version([user.pk])
        audit.record(
            actor=actor,
            action="department.primary_changed",
            entity_type="user",
            entity_id=str(user.pk),
            metadata={
                "before": str(previous.department_id) if previous else None,
                "after": str(department_id),
            },
        )


def place_new_employee(*, actor: Actor, user: User, department_id: UUID) -> None:
    """Put a freshly created account into its first (primary) department.

    For the provisioning flow only: the caller has already checked that the actor
    may create accounts in this department (D018), so `department.manage` is not
    required here. Runs inside the caller's transaction.
    """
    department = _open_department(department_id)
    DepartmentMembership.objects.create(user=user, department=department, is_primary=True)
    audit.record(
        actor=actor,
        action="department.member_added",
        entity_type="user",
        entity_id=str(user.pk),
        metadata={"department_id": str(department.pk), "is_primary": True},
    )


# --- Managers ---------------------------------------------------------------


def _sync_manager_role(actor: Actor, user: User) -> None:
    manages_any = DepartmentManager.objects.filter(user_id=user.pk).exists()
    access.sync_system_role(
        actor=actor, user=user, role_key=DEPARTMENT_MANAGER_ROLE_KEY, should_hold=manages_any
    )
    if not manages_any:
        # D046: reading every department's bonuses is given to managers only.
        access.sync_system_role(
            actor=actor, user=user, role_key=BONUS_VIEWER_ROLE_KEY, should_hold=False
        )


def add_manager(
    *, actor: Actor, department_id: UUID, user_id: UUID, designated: bool = False
) -> DepartmentManager:
    """Make an employee a manager of a department.

    The first manager of a department becomes its designated one. `designated=True`
    moves the designation to this manager explicitly.
    """
    _require_manage(actor)
    with transaction.atomic():
        department = _open_department(department_id)
        user = _active_user(user_id)
        manager, created = DepartmentManager.objects.get_or_create(department=department, user=user)
        has_designated = (
            DepartmentManager.objects.filter(department=department, is_designated=True)
            .exclude(pk=manager.pk)
            .exists()
        )
        make_designated = (designated or not has_designated) and not manager.is_designated
        if make_designated:
            DepartmentManager.objects.filter(department=department, is_designated=True).update(
                is_designated=False
            )
            manager.is_designated = True
            manager.save(update_fields=["is_designated"])
        if created or make_designated:
            _sync_manager_role(actor, user)
            access.bump_permissions_version([user.pk])
            audit.record(
                actor=actor,
                action="department.manager_added" if created else "department.manager_designated",
                entity_type="user",
                entity_id=str(user.pk),
                metadata={
                    "department_id": str(department.pk),
                    "is_designated": manager.is_designated,
                },
            )
    return manager


def remove_manager(*, actor: Actor, department_id: UUID, user_id: UUID) -> bool:
    """Stop an employee managing a department. Returns False if they did not.

    The designated manager can be removed only when they are the last manager of
    the department or after the designation has been moved to somebody else.
    """
    _require_manage(actor)
    with transaction.atomic():
        Department.objects.select_for_update().filter(pk=department_id).first()
        manager = DepartmentManager.objects.filter(
            department_id=department_id, user_id=user_id
        ).first()
        if manager is None:
            return False
        if (
            manager.is_designated
            and DepartmentManager.objects.filter(department_id=department_id)
            .exclude(pk=manager.pk)
            .exists()
        ):
            raise DomainError(
                "designated_manager_required",
                "Designate another manager of the department first.",
            )
        user = manager.user
        manager.delete()
        _sync_manager_role(actor, user)
        access.bump_permissions_version([user_id])
        audit.record(
            actor=actor,
            action="department.manager_removed",
            entity_type="user",
            entity_id=str(user_id),
            metadata={"department_id": str(department_id)},
        )
    return True


def forget_user(*, actor: Actor, user: User) -> int:
    """Take an account that is being deleted out of the structure: its
    departments, the departments it managed and the top of the tree. Called by
    the service that deletes the account, inside its transaction and after its
    own checks. Returns the number of departments left."""
    managed = DepartmentManager.objects.filter(user_id=user.pk)
    managed_ids = [str(pk) for pk in managed.values_list("department_id", flat=True)]
    if managed_ids:
        managed.delete()
        _sync_manager_role(actor, user)
    memberships = DepartmentMembership.objects.filter(user_id=user.pk)
    member_ids = [str(pk) for pk in memberships.values_list("department_id", flat=True)]
    memberships.delete()
    was_head = bool(CompanyHead.objects.filter(user_id=user.pk).update(user=None))
    was_co_head, _ = CompanyCoHead.objects.filter(user_id=user.pk).delete()
    if was_head or was_co_head:
        access.sync_system_role(
            actor=actor, user=user, role_key=COMPANY_HEAD_ROLE_KEY, should_hold=False
        )
    access.bump_permissions_version([user.pk])
    if managed_ids or member_ids:
        audit.record(
            actor=actor,
            action="department.user_forgotten",
            entity_type="user",
            entity_id=str(user.pk),
            metadata={"member_of": member_ids, "managed": managed_ids},
        )
    return len(member_ids)


def delete_department(
    *, actor: Actor, department_id: UUID, transfer_to: UUID | None = None
) -> None:
    """Delete a department for good (owner's decision D043).

    Every task has exactly one responsible department, so a department that
    has tasks is deleted only together with naming the department that takes
    them over. A project has no main department (D056): the deleted department
    simply leaves its projects. Its
    employees stay in the company — they only leave this department (another of
    their departments becomes the primary one) and the projects they took part
    in on its behalf. Request templates simply stop being offered in it.
    """
    _require_manage(actor)
    from crm.projects import services as projects
    from crm.request_templates import services as templates
    from crm.tasks import services as tasks

    with transaction.atomic():
        department = Department.objects.select_for_update().filter(pk=department_id).first()
        if department is None:
            raise DomainError("department_not_found", "No such department.")
        heir: Department | None = None
        if transfer_to is not None:
            if transfer_to == department.pk:
                raise DomainError("invalid_transfer", "A department cannot take over its own work.")
            heir = _open_department(transfer_to)
        task_count = tasks.count_of_department(department.pk)
        if heir is None and task_count:
            raise DomainError(
                "department_not_empty",
                "The department has tasks; choose a department to take them over.",
                details={"tasks": str(task_count), "projects": "0"},
            )
        if heir is not None:
            tasks.move_to_department(source=department.pk, target=heir.pk)
        left_projects = projects.forget_department(department.pk)
        templates.forget_department(department.pk)

        affected = set(department.managers.values_list("user_id", flat=True))
        managers = list(User.objects.filter(pk__in=affected))
        department.managers.all().delete()
        for manager in managers:
            _sync_manager_role(actor, manager)
        members = list(department.memberships.all())
        affected.update(membership.user_id for membership in members)
        orphaned = [m.user_id for m in members if m.is_primary]
        department.memberships.all().delete()
        for user_id in orphaned:
            # Somebody's primary department is gone: their oldest remaining one
            # takes its place, so the "exactly one primary" rule keeps holding.
            successor = (
                DepartmentMembership.objects.filter(user_id=user_id)
                .order_by("created_at", "pk")
                .first()
            )
            if successor is not None:
                successor.is_primary = True
                successor.save(update_fields=["is_primary"])
        if heir is not None:
            affected.update(heir.managers.values_list("user_id", flat=True))
        access.bump_permissions_version(affected)
        audit.record(
            actor=actor,
            action="department.deleted",
            entity_type="department",
            entity_id=str(department.pk),
            metadata={
                "name": department.name,
                "transferred_to": str(heir.pk) if heir else None,
                "tasks_moved": task_count if heir else 0,
                "members_released": len(members),
                "project_participations_removed": left_projects,
            },
        )
        department.delete()


# --- The whole structure, for every employee --------------------------------


@dataclass(frozen=True, slots=True)
class Structure:
    head: CompanyHead
    # D067: the other accounts at the top, beside the head's own.
    co_heads: list[User]
    departments: list[Department]
    unplaced: list[User]


def structure(*, actor: Actor) -> Structure:
    """The company as a tree, for any employee (owner's decision D044): the top,
    every open department with its managers and members, and the active people
    who are in no open department. Names and departments only — it opens no
    task and changes nothing about who may edit the structure."""
    access.require_permission(actor, "structure.read", at_least=Scope.COMPANY)
    head = CompanyHead.objects.select_related("user").filter(pk=CompanyHead.SINGLETON_ID).first()
    departments = list(Department.objects.filter(is_active=True).order_by("name"))
    unplaced = (
        User.objects.filter(is_active=True, deleted_at__isnull=True)
        .exclude(department_memberships__department__is_active=True)
        .exclude(managed_departments__department__is_active=True)
        .order_by("display_name", "crm_login")
    )
    return Structure(
        head=head if head is not None else CompanyHead(),
        co_heads=co_heads(),
        departments=departments,
        unplaced=list(unplaced),
    )


# --- The top of the company structure ---------------------------------------

HEAD_TITLE_MAX_LENGTH = 150


class _Keep:
    """Marks an argument that was not given (None means "detach the account")."""


KEEP = _Keep()


def co_heads() -> list[User]:
    """The other accounts at the top of the company, in the order they were added."""
    return [
        link.user
        for link in CompanyCoHead.objects.select_related("user").filter(
            user__deleted_at__isnull=True
        )
    ]


def _stands_at_top(user_id: UUID) -> bool:
    return (
        CompanyHead.objects.filter(user_id=user_id).exists()
        or CompanyCoHead.objects.filter(user_id=user_id).exists()
    )


def add_company_head(*, actor: Actor, user_id: UUID) -> CompanyHead:
    """Put one more account at the top of the company (D067). It gets the same
    built-in `company_head` role as the first one: it reads everything the
    departments have and changes nothing by that."""
    _require_manage(actor)
    with transaction.atomic():
        head, _created = CompanyHead.objects.select_for_update().get_or_create(
            pk=CompanyHead.SINGLETON_ID
        )
        user = _active_user(user_id)
        if head.user_id == user.pk or CompanyCoHead.objects.filter(user=user).exists():
            raise DomainError("already_head", "This account already stands at the top.")
        CompanyCoHead.objects.create(user=user)
        access.sync_system_role(
            actor=actor, user=user, role_key=COMPANY_HEAD_ROLE_KEY, should_hold=True
        )
        audit.record(
            actor=actor,
            action="structure.head_added",
            entity_type="company_head",
            entity_id=str(head.pk),
            metadata={"user_id": str(user.pk)},
        )
    return head


def remove_company_head(*, actor: Actor, user_id: UUID) -> CompanyHead:
    """Take one of the additional accounts from the top. The first account is
    changed with `set_company_head`."""
    _require_manage(actor)
    with transaction.atomic():
        head, _created = CompanyHead.objects.select_for_update().get_or_create(
            pk=CompanyHead.SINGLETON_ID
        )
        link = CompanyCoHead.objects.select_related("user").filter(user_id=user_id).first()
        if link is None:
            raise DomainError("head_not_found", "This account does not stand at the top.")
        user = link.user
        link.delete()
        if not _stands_at_top(user.pk):
            access.sync_system_role(
                actor=actor, user=user, role_key=COMPANY_HEAD_ROLE_KEY, should_hold=False
            )
        audit.record(
            actor=actor,
            action="structure.head_removed",
            entity_type="company_head",
            entity_id=str(head.pk),
            metadata={"user_id": str(user.pk)},
        )
    return head


def company_head(*, actor: Actor) -> CompanyHead:
    """What stands at the top of the structure, for anybody who may see departments."""
    access.require_department_scope(actor, "department.read")
    head = CompanyHead.objects.select_related("user").filter(pk=CompanyHead.SINGLETON_ID).first()
    return head if head is not None else CompanyHead()


def set_company_head(
    *, actor: Actor, title: str | _Keep = KEEP, user_id: UUID | _Keep | None = KEEP
) -> CompanyHead:
    """Change the caption at the top of the structure and/or the account attached to it.

    D048: the attached account reads everything the departments have (the
    built-in `company_head` role). The role follows the account: it is taken
    from the previous one and given to the new one in the same transaction.
    """
    _require_manage(actor)
    with transaction.atomic():
        head, _created = CompanyHead.objects.select_for_update().get_or_create(
            pk=CompanyHead.SINGLETON_ID
        )
        before = {"title": head.title, "user_id": str(head.user_id) if head.user_id else None}
        if not isinstance(title, _Keep):
            clean = " ".join(title.split())
            if len(clean) > HEAD_TITLE_MAX_LENGTH:
                raise DomainError("invalid_head_title", "The caption is too long.")
            head.title = clean
        previous = head.user
        if not isinstance(user_id, _Keep):
            head.user = None if user_id is None else _active_user(user_id)
            if head.user is not None:
                # Already at the top as one more account: now it is the first one.
                CompanyCoHead.objects.filter(user_id=head.user.pk).delete()
        after = {"title": head.title, "user_id": str(head.user_id) if head.user_id else None}
        if after != before:
            head.save()
            if after["user_id"] != before["user_id"]:
                for holder, should_hold in ((previous, False), (head.user, True)):
                    if holder is not None and (should_hold or not _stands_at_top(holder.pk)):
                        access.sync_system_role(
                            actor=actor,
                            user=holder,
                            role_key=COMPANY_HEAD_ROLE_KEY,
                            should_hold=should_hold,
                        )
            audit.record(
                actor=actor,
                action="structure.head_changed",
                entity_type="company_head",
                entity_id=str(head.pk),
                metadata={"before": before, "after": after},
            )
    return head
