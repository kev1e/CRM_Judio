"""Telegram notifications about tasks (S6; D012, D017, Q23).

* A notification is a row of the outbox, written in the same transaction as the
  change; a Celery task sends it after the commit. A change that is rolled back
  notifies nobody, and Telegram being down never fails the change.
* Nothing is decided when the row is written except who *might* be told. Right
  before sending, everything is read again: the recipient must still be active,
  bound to Telegram and **able to read the task** (Q23: "re-check at dispatch").
  Otherwise the message is skipped.
* The text is composed at that moment and stored nowhere. A comment's text is
  never sent — the message only says that there is one.

PROVISIONAL (docs/OPEN_QUESTIONS.md): who is told about what, the wording, the
retry schedule, the time zone of dates in messages. Mentions, checkpoint
notifications, deadline reminders, the managers' digests, the user's own
settings and in-CRM notifications are not built. The employee's morning list is
(D047).
"""

import logging
from collections.abc import Iterable
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Case, F, IntegerField, QuerySet, Value, When
from django.utils import timezone

from crm.access import services as access
from crm.access.permissions import Scope
from crm.common.actors import Actor
from crm.identity.models import User
from crm.notifications.models import Kind, Notification, Status
from crm.organization.models import Department, DepartmentManager, DepartmentMembership
from crm.projects import services as projects
from crm.projects.models import (
    InvitationState,
    Project,
    ProjectDepartment,
    ProjectInvitation,
    ProjectMember,
)
from crm.tasks import policy
from crm.tasks.models import Priority, StatusCategory, Task
from crm.telegram import texts
from crm.telegram.gateway import (
    TaskMessage,
    TelegramRefusedError,
    TelegramUnavailableError,
    get_gateway,
)

logger = logging.getLogger(__name__)


# --- Writing to the outbox (called by domain services, inside their transaction)


def _enqueue(notification_id: UUID) -> None:
    from crm.notifications.tasks import deliver_notification

    try:
        deliver_notification.delay(str(notification_id))
    except Exception:
        # The queue is down. The row stays pending; the change itself succeeded.
        logger.exception("Could not enqueue notification %s", notification_id)


def _notify(
    kind: Kind,
    actor: Actor,
    recipient_ids: Iterable[UUID],
    *,
    task: Task | None = None,
    invitation: ProjectInvitation | None = None,
) -> None:
    author_id = actor.user.pk if actor.user else None
    # Nobody is told about what they did themselves.
    wanted = {pk for pk in recipient_ids if pk != author_id}
    for recipient_id in sorted(wanted):
        notification = Notification.objects.create(
            recipient_id=recipient_id, kind=kind, task=task, invitation=invitation, actor=actor.user
        )
        transaction.on_commit(lambda pk=notification.pk: _enqueue(pk))  # type: ignore[misc]


def _manager_ids(task: Task) -> set[UUID]:
    return set(
        DepartmentManager.objects.filter(
            department_id=task.responsible_department_id, user__is_active=True
        ).values_list("user_id", flat=True)
    )


def task_assigned(*, task: Task, actor: Actor) -> None:
    """A task was created for somebody or handed to somebody else."""
    _notify(Kind.TASK_ASSIGNED, actor, [task.assignee_id], task=task)


def deadline_changed(*, task: Task, actor: Actor) -> None:
    """D017: the assignee moved the deadline — the department's managers are
    told; when a manager moved it, the assignee is told."""
    _notify(Kind.DEADLINE_CHANGED, actor, _manager_ids(task) | {task.assignee_id}, task=task)


def comment_added(*, task: Task, actor: Actor) -> None:
    _notify(Kind.COMMENT_ADDED, actor, _manager_ids(task) | {task.assignee_id}, task=task)


def status_changed(*, task: Task, actor: Actor) -> None:
    """The task moved to another status or was completed: the other side is told
    (the managers when the assignee did it, the assignee when a manager did)."""
    _notify(Kind.STATUS_CHANGED, actor, _manager_ids(task) | {task.assignee_id}, task=task)


def task_completed(*, task: Task, actor: Actor) -> None:
    """The task is done (owner's request, D047): the managers of its department
    and whoever set the task are told at once; the assignee too, when somebody
    else completed it."""
    recipients = _manager_ids(task) | {task.author_id, task.assignee_id}
    _notify(Kind.TASK_COMPLETED, actor, recipients, task=task)


# --- The morning list (owner's request, D047) --------------------------------

OPEN_CATEGORIES = (StatusCategory.NEW, StatusCategory.ACTIVE)
PRIORITY_ORDER = (Priority.URGENT, Priority.HIGH, Priority.NORMAL, Priority.LOW)
DIGEST_WINDOW = timedelta(hours=3)
DIGEST_LIMIT = 20


def _to_do(recipient: User) -> QuerySet[Task]:
    """The recipient's open tasks they may read now, the most important first:
    by priority, then the nearest deadline, tasks without one last."""
    rank = Case(
        *(When(priority=priority, then=Value(i)) for i, priority in enumerate(PRIORITY_ORDER)),
        default=Value(len(PRIORITY_ORDER)),
        output_field=IntegerField(),
    )
    return (
        policy.readable(Actor.for_user(recipient))
        .filter(
            assignee=recipient,
            archived_at__isnull=True,
            deleted_at__isnull=True,
            status__category__in=OPEN_CATEGORIES,
        )
        .annotate(rank=rank)
        .order_by("rank", F("due_at").asc(nulls_last=True), "created_at", "pk")
    )


def schedule_morning_digests(*, now: datetime | None = None) -> int:
    """Put today's morning list into the outbox for everybody who has open
    tasks. Called often by the scheduler; does something only in the morning
    window of a chosen weekday, and once per person and day. Returns how many
    lists were queued by this call."""
    zone = ZoneInfo(settings.NOTIFICATION_TIME_ZONE)
    local = (now or timezone.now()).astimezone(zone)
    if local.isoweekday() not in settings.MORNING_DIGEST_WEEKDAYS:
        return 0
    start = datetime.combine(local.date(), settings.MORNING_DIGEST_TIME, tzinfo=zone)
    if not start <= local < start + DIGEST_WINDOW:
        return 0
    recipients = (
        User.objects.filter(
            is_active=True,
            deleted_at__isnull=True,
            telegram_user_id__isnull=False,
            assigned_tasks__archived_at__isnull=True,
            assigned_tasks__deleted_at__isnull=True,
            assigned_tasks__status__category__in=OPEN_CATEGORIES,
        )
        .distinct()
        .values_list("pk", flat=True)
    )
    queued = 0
    for recipient_id in recipients:
        try:
            with transaction.atomic():
                notification, created = Notification.objects.get_or_create(
                    recipient_id=recipient_id, kind=Kind.MORNING_DIGEST, digest_date=local.date()
                )
        except IntegrityError:
            continue  # another worker queued it a moment ago
        if created:
            queued += 1
            transaction.on_commit(lambda pk=notification.pk: _enqueue(pk))  # type: ignore[misc]
    return queued


def invitation_requested(*, invitation: ProjectInvitation, actor: Actor) -> None:
    """Q10: the managers of the employee's department are asked to decide."""
    managers = DepartmentManager.objects.filter(
        department_id=invitation.participation_department_id, user__is_active=True
    ).values_list("user_id", flat=True)
    _notify(Kind.INVITATION_REQUESTED, actor, managers, invitation=invitation)


def invitation_decided(*, invitation: ProjectInvitation, actor: Actor) -> None:
    """Whoever asked learns the decision; an approved employee learns they joined."""
    _notify(Kind.INVITATION_DECIDED, actor, [invitation.requested_by_id], invitation=invitation)
    if invitation.state == InvitationState.APPROVED:
        _notify(Kind.PROJECT_JOINED, actor, [invitation.user_id], invitation=invitation)


def employee_shared(*, employee: User, department: Department, actor: Actor) -> None:
    """D055: an employee who already has a department was put into one more.
    The managers of the employee's other departments are told."""
    others = DepartmentMembership.objects.filter(
        user_id=employee.pk, department__is_active=True
    ).exclude(department_id=department.pk)
    managers = DepartmentManager.objects.filter(
        department_id__in=others.values("department_id"), user__is_active=True
    ).values_list("user_id", flat=True)
    author_id = actor.user.pk if actor.user else None
    for recipient_id in sorted(set(managers) - {author_id, employee.pk}):
        notification = Notification.objects.create(
            recipient_id=recipient_id,
            kind=Kind.EMPLOYEE_SHARED,
            employee=employee,
            department=department,
            actor=actor.user,
        )
        transaction.on_commit(lambda pk=notification.pk: _enqueue(pk))  # type: ignore[misc]


def project_department_added(*, project: Project, department: Department, actor: Actor) -> None:
    """D056: a department was put into a project; its managers are told."""
    managers = DepartmentManager.objects.filter(
        department_id=department.pk, user__is_active=True
    ).values_list("user_id", flat=True)
    author_id = actor.user.pk if actor.user else None
    for recipient_id in sorted(set(managers) - {author_id}):
        notification = Notification.objects.create(
            recipient_id=recipient_id,
            kind=Kind.PROJECT_DEPARTMENT_ADDED,
            project=project,
            department=department,
            actor=actor.user,
        )
        transaction.on_commit(lambda pk=notification.pk: _enqueue(pk))  # type: ignore[misc]


# --- Sending (called by the Celery task) ------------------------------------


def _finish(notification: Notification, status: Status, reason: str = "") -> None:
    notification.status = status
    notification.reason = reason
    notification.finished_at = timezone.now()
    notification.save(update_fields=["status", "reason", "finished_at", "attempts"])


def _why_not_task(recipient: User, task: Task) -> str | None:
    if task.deleted_at is not None:
        return "task_deleted"
    # The same check as opening the task in the CRM (D003, D020).
    if not policy.allowed(Actor.for_user(recipient), policy.READ, task):
        return "no_access"
    return None


def _why_not_invitation(
    notification: Notification, invitation: ProjectInvitation, recipient: User
) -> str | None:
    actor = Actor.for_user(recipient)
    if notification.kind == Kind.INVITATION_REQUESTED:
        # Still waiting, and still this person's to decide.
        if invitation.state != InvitationState.PENDING:
            return "already_decided"
        if not projects.invitations_to_decide(actor).filter(pk=invitation.pk).exists():
            return "no_access"
    elif notification.kind == Kind.INVITATION_DECIDED:
        if not projects.can_manage(actor, invitation.project):
            return "no_access"
    elif not ProjectMember.objects.filter(
        project_id=invitation.project_id, user_id=recipient.pk
    ).exists():
        return "no_access"
    return None


def _why_not_shared(notification: Notification, recipient: User) -> str | None:
    """Still true: the employee is in the new department, and the recipient
    still manages another department of theirs."""
    employee_id, department_id = notification.employee_id, notification.department_id
    if employee_id is None or department_id is None:
        return "no_access"
    memberships = DepartmentMembership.objects.filter(
        user_id=employee_id, department__is_active=True
    )
    if not memberships.filter(department_id=department_id).exists():
        return "outdated"
    if not DepartmentManager.objects.filter(
        user_id=recipient.pk,
        department_id__in=memberships.exclude(department_id=department_id).values("department_id"),
    ).exists():
        return "no_access"
    return None


def _why_not_project_department(notification: Notification, recipient: User) -> str | None:
    """Still true: the department is in the project, and the recipient manages it."""
    project_id, department_id = notification.project_id, notification.department_id
    if project_id is None or department_id is None:
        return "no_access"
    if not ProjectDepartment.objects.filter(
        project_id=project_id, department_id=department_id
    ).exists():
        return "outdated"
    if not DepartmentManager.objects.filter(
        user_id=recipient.pk, department_id=department_id, department__is_active=True
    ).exists():
        return "no_access"
    return None


def _why_not(notification: Notification, recipient: User) -> str | None:
    if not recipient.is_active:
        return "recipient_inactive"
    if recipient.telegram_user_id is None:
        return "no_telegram"
    if notification.kind == Kind.MORNING_DIGEST:
        return None if _to_do(recipient).exists() else "nothing_to_do"
    if notification.task is not None:
        return _why_not_task(recipient, notification.task)
    if notification.invitation is not None:
        return _why_not_invitation(notification, notification.invitation, recipient)
    if notification.kind == Kind.EMPLOYEE_SHARED:
        return _why_not_shared(notification, recipient)
    if notification.kind == Kind.PROJECT_DEPARTMENT_ADDED:
        return _why_not_project_department(notification, recipient)
    return "no_access"  # unreachable: the table requires one of the two


def _task_message(notification: Notification, recipient: User, task: Task) -> tuple[str, str]:
    zone = ZoneInfo(settings.NOTIFICATION_TIME_ZONE)
    due = f"{task.due_at.astimezone(zone):%d.%m.%Y %H:%M %Z}" if task.due_at else None
    actor = notification.actor.display_name if notification.actor else None
    if notification.kind == Kind.TASK_ASSIGNED:
        text = texts.task_assigned(
            title=task.title,
            is_request=task.task_type == "request",
            department=task.responsible_department.name,
            due=due,
            actor=actor,
        )
    elif notification.kind == Kind.DEADLINE_CHANGED:
        text = texts.deadline_changed(title=task.title, due=due, actor=actor)
    elif notification.kind == Kind.TASK_COMPLETED:
        text = texts.task_completed(
            title=task.title,
            department=task.responsible_department.name,
            assignee=task.assignee.display_name,
            actor=actor,
        )
    elif notification.kind == Kind.STATUS_CHANGED:
        text = texts.status_changed(
            title=task.title,
            status=task.status.name,
            completed=task.completed_at is not None,
            actor=actor,
        )
    else:
        text = texts.comment_added(title=task.title, actor=actor)
    # The assignee finds the task on their own board; a manager — among all
    # tasks; a completed task is in the archive.
    if task.archived_at is not None:
        view = "view=archive&"
    else:
        if task.assignee_id == recipient.pk:
            view = ""
        elif (
            task.author_id == recipient.pk
            and access.scope_for(Actor.for_user(recipient), policy.READ) is Scope.OWN
        ):
            # D051: an employee finds a task they set in "set by me"; a manager
            # or anybody with a wider view — among all tasks, as before.
            view = "view=set&"
        else:
            view = "view=all&"
    return text, f"{settings.WEB_PUBLIC_URL}/?{view}task={task.pk}"


def _invitation_message(
    notification: Notification, invitation: ProjectInvitation
) -> tuple[str, str]:
    actor = notification.actor.display_name if notification.actor else None
    project = invitation.project.name
    if notification.kind == Kind.INVITATION_REQUESTED:
        text = texts.invitation_requested(
            project=project,
            employee=invitation.user.display_name,
            department=invitation.participation_department.name,
            actor=actor,
        )
    elif notification.kind == Kind.INVITATION_DECIDED:
        text = texts.invitation_decided(
            project=project,
            employee=invitation.user.display_name,
            approved=invitation.state == InvitationState.APPROVED,
            actor=actor,
        )
    else:
        text = texts.project_joined(project=project)
    return text, f"{settings.WEB_PUBLIC_URL}/projects"


def _digest_message(recipient: User) -> tuple[str, str]:
    zone = ZoneInfo(settings.NOTIFICATION_TIME_ZONE)
    now = timezone.now()
    today = now.astimezone(zone).date()
    tasks = _to_do(recipient)
    groups: dict[str, list[tuple[str, str | None, bool]]] = {}
    for task in tasks[:DIGEST_LIMIT]:
        due = None
        if task.due_at is not None:
            local = task.due_at.astimezone(zone)
            due = f"сегодня {local:%H:%M}" if local.date() == today else f"{local:%d.%m %H:%M}"
        overdue = task.due_at is not None and task.due_at < now
        groups.setdefault(task.priority, []).append((task.title, due, overdue))
    text = texts.morning_digest(
        groups=[(p.value, groups[p.value]) for p in PRIORITY_ORDER if p.value in groups],
        total=tasks.count(),
    )
    return text, f"{settings.WEB_PUBLIC_URL}/"


def _message(notification: Notification, recipient: User) -> TaskMessage:
    if notification.kind == Kind.MORNING_DIGEST:
        text, url = _digest_message(recipient)
    elif notification.task is not None:
        text, url = _task_message(notification, recipient, notification.task)
    elif notification.invitation is not None:
        text, url = _invitation_message(notification, notification.invitation)
    elif notification.project is not None and notification.department is not None:
        text = texts.project_department_added(
            project=notification.project.name,
            department=notification.department.name,
            actor=notification.actor.display_name if notification.actor else None,
        )
        url = f"{settings.WEB_PUBLIC_URL}/projects"
    elif notification.employee is not None and notification.department is not None:
        text = texts.employee_shared(
            employee=notification.employee.display_name,
            department=notification.department.name,
            actor=notification.actor.display_name if notification.actor else None,
        )
        url = f"{settings.WEB_PUBLIC_URL}/structure"
    else:  # unreachable: `_why_not` has already refused such a row
        raise ValueError("A notification without a subject.")
    return TaskMessage(chat_id=recipient.telegram_user_id or 0, text=text, url=url)


def deliver(notification_id: UUID) -> None:
    """Send one notification, once. Raises `TelegramUnavailableError` when a
    retry may help; every other outcome is recorded on the row."""
    retry = False
    with transaction.atomic():
        notification = (
            Notification.objects.select_for_update(of=("self",))
            .select_related(
                "recipient",
                "actor",
                "task__responsible_department",
                "task__status",
                "task__assignee",
                "invitation__project",
                "invitation__user",
                "invitation__participation_department",
                "employee",
                "department",
                "project",
            )
            .filter(pk=notification_id)
            .first()
        )
        # Sent, skipped or failed already (a repeated delivery of the job).
        if notification is None or notification.status != Status.PENDING:
            return
        recipient = notification.recipient
        reason = _why_not(notification, recipient)
        if reason is not None:
            _finish(notification, Status.SKIPPED, reason)
            return
        notification.attempts += 1
        try:
            get_gateway().send_task_message(_message(notification, recipient))
        except TelegramRefusedError:
            # Blocked the bot, never started it, or the bot is misconfigured.
            _finish(notification, Status.FAILED, "telegram_refused")
            return
        except TelegramUnavailableError:
            notification.save(update_fields=["attempts"])
            retry = True
        else:
            _finish(notification, Status.SENT)
    if retry:
        # Outside the transaction, so that the attempt count is kept.
        raise TelegramUnavailableError("temporary")


def give_up(notification_id: UUID) -> None:
    """No retries left: record the failure. The message is not sent later."""
    with transaction.atomic():
        notification = Notification.objects.select_for_update().filter(pk=notification_id).first()
        if notification is not None and notification.status == Status.PENDING:
            _finish(notification, Status.FAILED, "telegram_unavailable")
            logger.error("Notification %s could not be delivered", notification_id)
