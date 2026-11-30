"""Statistics of an employee's work: how many tasks are done and cancelled, how
many are waiting and in work, and how long their tasks stay in each of the two.

Who sees whom:

* everybody sees their own figures;
* whoever may list accounts (`user.read`) also sees those people: a manager —
  the employees of the departments they manage, the administrator — everybody.

The figures are counted **only over tasks the viewer may read** (`policy.readable`),
so a statistic never tells more than the board would: a manager sees an
employee's work in the departments that manager runs, not elsewhere.
"""

from dataclasses import dataclass
from datetime import datetime

from django.db.models import Count
from django.utils import timezone

from crm.access import services as access
from crm.common.actors import Actor
from crm.identity import users as accounts
from crm.identity.models import User
from crm.tasks import policy
from crm.tasks.models import StatusCategory, StatusPeriod
from crm.tasks.timeline import TIMED


@dataclass(frozen=True, slots=True)
class EmployeeStatistics:
    user: User
    completed: int
    cancelled: int
    # On the board right now.
    waiting: int
    in_work: int
    # Seconds the person's tasks spent before work started / in work, and over
    # how many tasks: the average is the first divided by the second.
    seconds_waiting: int
    seconds_in_work: int
    tasks_waited: int
    tasks_worked: int


def visible_people(actor: Actor) -> list[User]:
    """The viewer themselves and everybody whose account they may list."""
    if actor.user is None:
        return []
    people = {actor.user.pk: actor.user}
    if access.department_scope(actor, "user.read"):
        for user in accounts.list_users(actor=actor).filter(is_active=True):
            people.setdefault(user.pk, user)
    return sorted(people.values(), key=lambda user: (user.display_name.lower(), user.crm_login))


def for_employees(actor: Actor, *, now: datetime | None = None) -> list[EmployeeStatistics]:
    moment = now or timezone.now()
    people = visible_people(actor)
    ids = [user.pk for user in people]
    tasks = policy.readable(actor).filter(deleted_at__isnull=True, assignee_id__in=ids)

    counts: dict[tuple[object, str, bool], int] = {}
    rows = tasks.values("assignee_id", "status__category", "archived_at").annotate(n=Count("pk"))
    for row in rows:
        key = (row["assignee_id"], row["status__category"], row["archived_at"] is None)
        counts[key] = counts.get(key, 0) + row["n"]

    def count(user_id: object, kind: str, *, on_board_only: bool) -> int:
        on_board = counts.get((user_id, kind, True), 0)
        return on_board if on_board_only else on_board + counts.get((user_id, kind, False), 0)

    seconds: dict[tuple[object, str], float] = {}
    timed: dict[tuple[object, str], set[object]] = {}
    periods = StatusPeriod.objects.filter(
        task__in=policy.readable(actor).filter(deleted_at__isnull=True),
        assignee_id__in=ids,
        category__in=TIMED,
    ).values_list("assignee_id", "category", "task_id", "started_at", "ended_at")
    for assignee_id, kind, task_id, started_at, ended_at in periods:
        spent = ((ended_at or moment) - started_at).total_seconds()
        seconds[(assignee_id, kind)] = seconds.get((assignee_id, kind), 0.0) + max(spent, 0.0)
        timed.setdefault((assignee_id, kind), set()).add(task_id)

    new, active = str(StatusCategory.NEW), str(StatusCategory.ACTIVE)
    return [
        EmployeeStatistics(
            user=user,
            completed=count(user.pk, StatusCategory.COMPLETED, on_board_only=False),
            cancelled=count(user.pk, StatusCategory.CANCELLED, on_board_only=False),
            waiting=count(user.pk, StatusCategory.NEW, on_board_only=True),
            in_work=count(user.pk, StatusCategory.ACTIVE, on_board_only=True),
            seconds_waiting=int(seconds.get((user.pk, new), 0)),
            seconds_in_work=int(seconds.get((user.pk, active), 0)),
            tasks_waited=len(timed.get((user.pk, new), ())),
            tasks_worked=len(timed.get((user.pk, active), ())),
        )
        for user in people
    ]
