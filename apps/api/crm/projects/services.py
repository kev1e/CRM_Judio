"""Projects, their departments, participants and cross-department invitations
(S4; D003, D004, D018, Q10, Q29, D054, D056).

* A project has no main department (D056). It lists the departments that take
  part in it; the managers of every one of them run the project on equal terms
  (`project.manage` in the managed departments), and so does every other
  department manager who is a participant (D054).
* Whoever creates a project picks its departments; the managers of each picked
  department are told. Departments are added and removed later the same way.
* A manager adds an employee of a department they manage directly. An employee
  of any other department is only *invited*: nothing is granted until a manager
  of the department the employee takes part from approves
  (`project.invitation.approve`), or a superuser holding that separate
  permission company-wide (Q29). The department a participant comes from
  becomes one of the project's departments.
* The requester names the department of participation; it must be one of the
  employee's current departments, both when asked and when decided (Q10).
* Taking part in a project shows the project and its participants. It never
  shows a task (D003): task access is decided by `crm.tasks.policy` alone.

Who sees a project: its participants, the managers of its departments, the
managers of a department somebody takes part from, and holders of a company-wide
`project.manage`.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from crm.access import services as access
from crm.access.permissions import Scope
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.identity.models import User
from crm.organization.models import Department, DepartmentMembership
from crm.projects.models import (
    InvitationState,
    Project,
    ProjectDepartment,
    ProjectInvitation,
    ProjectMember,
    ProjectZone,
    ZoneMember,
)

MANAGE = "project.manage"
# D048: seeing every project without running any (the head of the company).
READ_ALL = "project.read"
APPROVE = "project.invitation.approve"


@dataclass(frozen=True, slots=True)
class Joined:
    """What `add_participant` did: the person is in, or an approval is awaited."""

    member: ProjectMember | None
    invitation: ProjectInvitation | None


def _notifications() -> Any:
    # Imported late: notifications read projects when they are sent.
    from crm.notifications import services

    return services


def _log(actor: Actor, action: str, project: Project, **metadata: object) -> None:
    audit.record(
        actor=actor,
        action=action,
        entity_type="project",
        entity_id=str(project.pk),
        metadata=dict(metadata),
    )


def _clean_name(raw: str) -> str:
    name = " ".join(raw.split())
    if not name or len(name) > 150:
        raise DomainError("invalid_project_name", "A project needs a name of up to 150 characters.")
    return name


def _user(actor: Actor) -> User:
    if actor.user is None:
        raise PermissionDeniedError()
    return actor.user


# --- Reading ----------------------------------------------------------------


def visible_projects(actor: Actor) -> QuerySet[Project]:
    if actor.user is None:
        return Project.objects.none()
    scope = access.department_scope(actor, MANAGE)
    if scope.company or access.has_permission(actor, READ_ALL, at_least=Scope.COMPANY):
        return Project.objects.all()
    reach = Q(members__user=actor.user)
    if scope.department_ids:
        reach |= Q(departments__department_id__in=scope.department_ids)
        reach |= Q(members__participation_department_id__in=scope.department_ids)
    return Project.objects.filter(reach).distinct()


def can_manage(actor: Actor, project: Project) -> bool:
    """Whether the actor runs the project: a manager of one of its departments
    (D056), or a manager of any department who takes part in it (D054)."""
    scope = access.department_scope(actor, MANAGE)
    if scope.company:
        return True
    if not scope.department_ids:
        return False
    if ProjectDepartment.objects.filter(
        project=project, department_id__in=scope.department_ids, department__is_active=True
    ).exists():
        return True
    return bool(
        actor.user is not None
        and scope.department_ids
        and ProjectMember.objects.filter(project=project, user=actor.user).exists()
    )


def _managed(actor: Actor, project_id: UUID) -> Project:
    """Lock a project the actor runs. One they cannot even see does not exist for them."""
    project = (
        Project.objects.select_for_update()
        .filter(pk__in=visible_projects(actor).values("pk"), pk=project_id)
        .first()
    )
    if project is None:
        raise DomainError("project_not_found", "No such project.")
    if not can_manage(actor, project):
        raise PermissionDeniedError()
    return project


def _open(project: Project) -> None:
    if not project.is_active:
        raise DomainError("project_closed", "The project is closed.")


def invitations_to_decide(actor: Actor) -> QuerySet[ProjectInvitation]:
    """Pending invitations the actor may approve or decline."""
    scope = access.department_scope(actor, APPROVE)
    pending = ProjectInvitation.objects.filter(state=InvitationState.PENDING).select_related(
        "project", "user", "participation_department", "requested_by"
    )
    if scope.company:
        return pending
    return pending.filter(participation_department_id__in=scope.department_ids)


def candidates(actor: Actor) -> QuerySet[User]:
    """Active employees who can be added or invited: names and departments only.

    PROVISIONAL (docs/OPEN_QUESTIONS.md): somebody who runs a project sees the
    company's list of employees with their departments in order to invite them.
    """
    if not access.department_scope(actor, MANAGE):
        raise PermissionDeniedError()
    return (
        User.objects.filter(is_active=True, department_memberships__department__is_active=True)
        .distinct()
        .order_by("display_name")
    )


# --- Projects ---------------------------------------------------------------


def departments_to_choose(actor: Actor) -> QuerySet[Department]:
    """Open departments somebody who runs projects may put into a project."""
    if not access.department_scope(actor, MANAGE):
        raise PermissionDeniedError()
    return Department.objects.filter(is_active=True).order_by("name")


def _link(project: Project, department_id: UUID) -> bool:
    """Make the department one of the project's. Returns whether it was new."""
    _, created = ProjectDepartment.objects.get_or_create(
        project=project, department_id=department_id
    )
    return created


def create_project(*, actor: Actor, name: str, department_ids: Iterable[UUID]) -> Project:
    """Create a project with the departments that take part in it (D056). A
    manager includes at least one department they manage; the managers of every
    chosen department are told."""
    scope = access.require_department_scope(actor, MANAGE)
    creator = _user(actor)
    clean = _clean_name(name)
    chosen = list(dict.fromkeys(department_ids))
    if not chosen:
        raise DomainError("departments_required", "Choose at least one department.")
    departments = list(Department.objects.filter(pk__in=chosen, is_active=True))
    if len(departments) != len(chosen):
        raise DomainError("department_not_found", "No such open department.")
    if not scope.company and not scope.covers_any(chosen):
        raise DomainError("own_department_required", "Include at least one department you manage.")
    try:
        with transaction.atomic():
            project = Project.objects.create(name=clean, created_by=creator)
            for department in departments:
                _link(project, department.pk)
            _log(
                actor,
                "project.created",
                project,
                department_ids=sorted(str(one.pk) for one in departments),
            )
            for department in departments:
                _notifications().project_department_added(
                    project=project, department=department, actor=actor
                )
    except IntegrityError as error:
        raise DomainError(
            "project_name_taken", "A project with this name already exists."
        ) from error
    return project


def add_department(*, actor: Actor, project_id: UUID, department_id: UUID) -> Project:
    """Bring one more department into the project; its managers are told."""
    with transaction.atomic():
        project = _managed(actor, project_id)
        _open(project)
        department = Department.objects.filter(pk=department_id, is_active=True).first()
        if department is None:
            raise DomainError("department_not_found", "No such open department.")
        if _link(project, department.pk):
            _log(actor, "project.department_added", project, department_id=str(department.pk))
            _notifications().project_department_added(
                project=project, department=department, actor=actor
            )
    return project


def remove_department(*, actor: Actor, project_id: UUID, department_id: UUID) -> Project:
    """Take a department out of the project. Not while its people take part,
    and not the last one."""
    with transaction.atomic():
        project = _managed(actor, project_id)
        link = ProjectDepartment.objects.filter(
            project=project, department_id=department_id
        ).first()
        if link is None:
            raise DomainError("department_not_found", "The department is not in the project.")
        if ProjectMember.objects.filter(
            project=project, participation_department_id=department_id
        ).exists():
            raise DomainError(
                "department_has_participants",
                "Remove the department's participants from the project first.",
            )
        if project.departments.count() == 1:
            raise DomainError("last_department", "A project keeps at least one department.")
        link.delete()
        _log(actor, "project.department_removed", project, department_id=str(department_id))
    return project


def rename_project(*, actor: Actor, project_id: UUID, name: str) -> Project:
    clean = _clean_name(name)
    try:
        with transaction.atomic():
            project = _managed(actor, project_id)
            if clean != project.name:
                project.name = clean
                project.save(update_fields=["name"])
                _log(actor, "project.renamed", project)
    except IntegrityError as error:
        raise DomainError(
            "project_name_taken", "A project with this name already exists."
        ) from error
    return project


def set_project_active(*, actor: Actor, project_id: UUID, active: bool) -> Project:
    """Closing a project cancels the invitations that were still waiting."""
    with transaction.atomic():
        project = _managed(actor, project_id)
        if project.is_active == active:
            return project
        project.is_active = active
        project.save(update_fields=["is_active"])
        cancelled = 0
        if not active:
            cancelled = project.invitations.filter(state=InvitationState.PENDING).update(
                state=InvitationState.CANCELLED,
                decided_by=_user(actor),
                decided_at=timezone.now(),
            )
        _log(
            actor,
            "project.reopened" if active else "project.closed",
            project,
            cancelled_invitations=cancelled,
        )
    return project


def delete_project(*, actor: Actor, project_id: UUID) -> None:
    """Delete a project for good (owner's decision D043): the project, its
    participants, zones and invitations disappear. Its tasks stay where they
    are and simply stop belonging to a project."""
    from crm.tasks import services as tasks

    with transaction.atomic():
        project = _managed(actor, project_id)
        detached = tasks.detach_from_project(project.pk)
        _log(
            actor,
            "project.deleted",
            project,
            name=project.name,
            participants=project.members.count(),
            tasks_detached=detached,
        )
        project.delete()


def forget_department(department_id: UUID) -> int:
    """A department that is being deleted leaves every project, and nobody
    takes part on its behalf any more. A project stays even without it."""
    ProjectDepartment.objects.filter(department_id=department_id).delete()
    ProjectInvitation.objects.filter(participation_department_id=department_id).delete()
    removed, _ = ProjectMember.objects.filter(participation_department_id=department_id).delete()
    return removed


def forget_user(*, actor: Actor, user: User) -> int:
    """Take an account that is being deleted out of every project. Called by
    the service that deletes the account, inside its transaction."""
    ProjectInvitation.objects.filter(user_id=user.pk).delete()
    members = ProjectMember.objects.filter(user_id=user.pk).select_related("project")
    count = 0
    for member in members:
        _log(actor, "project.member_removed", member.project, user_id=str(user.pk))
        member.delete()
        count += 1
    return count


# --- Participants -----------------------------------------------------------


def _employee_of(user_id: UUID, department_id: UUID) -> User:
    """The active employee, if they belong to that open department right now."""
    membership = (
        DepartmentMembership.objects.select_related("user")
        .filter(
            user_id=user_id,
            department_id=department_id,
            user__is_active=True,
            department__is_active=True,
        )
        .first()
    )
    if membership is None:
        raise DomainError(
            "not_in_department", "The employee does not belong to the chosen department."
        )
    return membership.user


def add_participant(
    *, actor: Actor, project_id: UUID, user_id: UUID, department_id: UUID
) -> Joined:
    """Add an employee of a department the actor manages, or invite one of
    another department. An invitation gives the employee nothing by itself."""
    with transaction.atomic():
        project = _managed(actor, project_id)
        _open(project)
        requester = _user(actor)
        user = _employee_of(user_id, department_id)
        if ProjectMember.objects.filter(project=project, user=user).exists():
            raise DomainError("already_member", "The employee already takes part in the project.")

        if access.department_scope(actor, MANAGE).covers(department_id):
            member = ProjectMember.objects.create(
                project=project,
                user=user,
                participation_department_id=department_id,
                added_by=requester,
            )
            _link(project, department_id)
            _log(
                actor,
                "project.member_added",
                project,
                user_id=str(user.pk),
                participation_department_id=str(department_id),
                via="direct",
            )
            return Joined(member=member, invitation=None)

        if ProjectInvitation.objects.filter(
            project=project, user=user, state=InvitationState.PENDING
        ).exists():
            raise DomainError("already_invited", "An invitation is already waiting for approval.")
        invitation = ProjectInvitation.objects.create(
            project=project,
            user=user,
            participation_department_id=department_id,
            requested_by=requester,
        )
        _log(
            actor,
            "project.invitation_requested",
            project,
            invitation_id=str(invitation.pk),
            user_id=str(user.pk),
            participation_department_id=str(department_id),
        )
        _notifications().invitation_requested(invitation=invitation, actor=actor)
        return Joined(member=None, invitation=invitation)


def remove_participant(*, actor: Actor, project_id: UUID, user_id: UUID) -> None:
    with transaction.atomic():
        project = _managed(actor, project_id)
        deleted, _ = ProjectMember.objects.filter(project=project, user_id=user_id).delete()
        if not deleted:
            raise DomainError("member_not_found", "The employee does not take part in the project.")
        _log(actor, "project.member_removed", project, user_id=str(user_id))


# --- Invitations ------------------------------------------------------------


def _pending(invitation_id: UUID) -> ProjectInvitation:
    invitation = (
        ProjectInvitation.objects.select_for_update(of=("self",))
        .select_related("project")
        .filter(pk=invitation_id)
        .first()
    )
    if invitation is None:
        raise DomainError("invitation_not_found", "No such invitation.")
    return invitation


def _decide(
    actor: Actor, invitation: ProjectInvitation, state: InvitationState, reason: str = ""
) -> None:
    invitation.state = state
    invitation.decided_by = _user(actor)
    invitation.decided_at = timezone.now()
    invitation.reason = reason.strip()[:500]
    invitation.save(update_fields=["state", "decided_by", "decided_at", "reason"])


def _require_approver(actor: Actor, invitation: ProjectInvitation) -> None:
    # Somebody without the right over this department learns nothing about the invitation.
    if not access.department_scope(actor, APPROVE).covers(invitation.participation_department_id):
        raise DomainError("invitation_not_found", "No such invitation.")
    if invitation.state != InvitationState.PENDING:
        raise DomainError("invitation_decided", "The invitation has already been decided.")


def approve_invitation(*, actor: Actor, invitation_id: UUID) -> ProjectMember:
    """The membership appears here and only here, together with the decision."""
    with transaction.atomic():
        invitation = _pending(invitation_id)
        _require_approver(actor, invitation)
        project = Project.objects.select_for_update().get(pk=invitation.project_id)
        _open(project)
        # Everything is checked again at the moment of the decision (Q10).
        user = _employee_of(invitation.user_id, invitation.participation_department_id)
        _decide(actor, invitation, InvitationState.APPROVED)
        member, _ = ProjectMember.objects.get_or_create(
            project=project,
            user=user,
            defaults={
                "participation_department_id": invitation.participation_department_id,
                "added_by": invitation.requested_by,
            },
        )
        _link(project, invitation.participation_department_id)
        _log(
            actor,
            "project.invitation_approved",
            project,
            invitation_id=str(invitation.pk),
            user_id=str(user.pk),
            participation_department_id=str(invitation.participation_department_id),
        )
        _notifications().invitation_decided(invitation=invitation, actor=actor)
    return member


def decline_invitation(*, actor: Actor, invitation_id: UUID, reason: str = "") -> None:
    with transaction.atomic():
        invitation = _pending(invitation_id)
        _require_approver(actor, invitation)
        _decide(actor, invitation, InvitationState.DECLINED, reason)
        _log(
            actor,
            "project.invitation_declined",
            invitation.project,
            invitation_id=str(invitation.pk),
            user_id=str(invitation.user_id),
        )
        _notifications().invitation_decided(invitation=invitation, actor=actor)


def cancel_invitation(*, actor: Actor, invitation_id: UUID) -> None:
    """The side that asked takes the invitation back."""
    with transaction.atomic():
        invitation = _pending(invitation_id)
        if not can_manage(actor, invitation.project):
            raise DomainError("invitation_not_found", "No such invitation.")
        if invitation.state != InvitationState.PENDING:
            raise DomainError("invitation_decided", "The invitation has already been decided.")
        _decide(actor, invitation, InvitationState.CANCELLED)
        _log(
            actor,
            "project.invitation_cancelled",
            invitation.project,
            invitation_id=str(invitation.pk),
            user_id=str(invitation.user_id),
        )


# --- Zones of responsibility ------------------------------------------------
#
# A project's own map: which areas it has, who works in each and who answers for
# it. Whoever runs the project draws it; everybody who sees the project sees it.
# It describes the project and opens nothing: no task becomes visible through it.


def _clean_zone_name(raw: str) -> str:
    name = " ".join(raw.split())
    if not name or len(name) > 150:
        raise DomainError("invalid_zone_name", "A zone needs a name of up to 150 characters.")
    return name


def _zone(project: Project, zone_id: UUID) -> ProjectZone:
    zone = ProjectZone.objects.select_for_update().filter(project=project, pk=zone_id).first()
    if zone is None:
        raise DomainError("zone_not_found", "No such zone in the project.")
    return zone


def create_zone(*, actor: Actor, project_id: UUID, name: str) -> ProjectZone:
    clean = _clean_zone_name(name)
    try:
        with transaction.atomic():
            project = _managed(actor, project_id)
            _open(project)
            zone = ProjectZone.objects.create(project=project, name=clean)
            _log(actor, "project.zone_created", project, zone_id=str(zone.pk), name=clean)
    except IntegrityError as error:
        raise DomainError("zone_name_taken", "The project already has such a zone.") from error
    return zone


def rename_zone(*, actor: Actor, project_id: UUID, zone_id: UUID, name: str) -> ProjectZone:
    clean = _clean_zone_name(name)
    try:
        with transaction.atomic():
            project = _managed(actor, project_id)
            _open(project)
            zone = _zone(project, zone_id)
            if zone.name != clean:
                before, zone.name = zone.name, clean
                zone.save(update_fields=["name"])
                _log(
                    actor,
                    "project.zone_renamed",
                    project,
                    zone_id=str(zone.pk),
                    before=before,
                    after=clean,
                )
    except IntegrityError as error:
        raise DomainError("zone_name_taken", "The project already has such a zone.") from error
    return zone


def delete_zone(*, actor: Actor, project_id: UUID, zone_id: UUID) -> None:
    with transaction.atomic():
        project = _managed(actor, project_id)
        zone = _zone(project, zone_id)
        _log(actor, "project.zone_deleted", project, zone_id=str(zone.pk), name=zone.name)
        zone.delete()


def put_into_zone(
    *, actor: Actor, project_id: UUID, zone_id: UUID, user_id: UUID, responsible: bool = False
) -> ZoneMember:
    """Put a participant of the project into a zone, or change whether they
    answer for it. Making somebody responsible takes that mark off the previous one."""
    with transaction.atomic():
        project = _managed(actor, project_id)
        _open(project)
        zone = _zone(project, zone_id)
        member = ProjectMember.objects.filter(project=project, user_id=user_id).first()
        if member is None:
            raise DomainError("member_not_found", "The employee does not take part in the project.")
        link = ZoneMember.objects.filter(zone=zone, member=member).first()
        if link is not None and link.is_responsible == responsible:
            return link
        if responsible:
            ZoneMember.objects.filter(zone=zone, is_responsible=True).update(is_responsible=False)
        if link is None:
            link = ZoneMember.objects.create(zone=zone, member=member, is_responsible=responsible)
        else:
            link.is_responsible = responsible
            link.save(update_fields=["is_responsible"])
        _log(
            actor,
            "project.zone_member_set",
            project,
            zone_id=str(zone.pk),
            user_id=str(user_id),
            is_responsible=responsible,
        )
    return link


def take_out_of_zone(*, actor: Actor, project_id: UUID, zone_id: UUID, user_id: UUID) -> None:
    with transaction.atomic():
        project = _managed(actor, project_id)
        zone = _zone(project, zone_id)
        deleted, _ = ZoneMember.objects.filter(zone=zone, member__user_id=user_id).delete()
        if not deleted:
            raise DomainError("zone_member_not_found", "The employee is not in this zone.")
        _log(
            actor,
            "project.zone_member_removed",
            project,
            zone_id=str(zone.pk),
            user_id=str(user_id),
        )
