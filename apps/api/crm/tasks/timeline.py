"""How long a task stays in each status (the time counter of a task).

`sync` is called after every change of a task. It keeps one open period while
the task is on the board and closes it when the status or the assignee changes,
or when the task leaves the board (archive, trash). Time in the archive and in
the trash is not counted.
"""

from collections.abc import Iterable
from datetime import datetime

from django.utils import timezone

from crm.tasks.models import StatusCategory, StatusPeriod, Task

# The kinds of status whose time is reported: before work started, and in work.
TIMED = (StatusCategory.NEW, StatusCategory.ACTIVE)


def sync(task: Task, *, now: datetime | None = None) -> None:
    """Bring the task's periods in line with its present state. Idempotent."""
    moment = now or timezone.now()
    on_board = task.archived_at is None and task.deleted_at is None
    current = (
        StatusPeriod.objects.select_for_update().filter(task=task, ended_at__isnull=True).first()
    )
    if current is not None and (
        not on_board
        or current.status_id != task.status_id
        or current.assignee_id != task.assignee_id
    ):
        current.ended_at = max(moment, current.started_at)
        current.save(update_fields=["ended_at"])
        current = None
    if on_board and current is None:
        StatusPeriod.objects.create(
            task=task,
            status_id=task.status_id,
            category=task.status.category,
            assignee_id=task.assignee_id,
            started_at=moment,
        )


def seconds_by_kind(
    periods: Iterable[StatusPeriod], *, now: datetime | None = None
) -> dict[str, int]:
    """Whole seconds spent before work started and in work. An open period runs until now."""
    moment = now or timezone.now()
    totals = {str(kind): 0.0 for kind in TIMED}
    for period in periods:
        if period.category in totals:
            end = period.ended_at or moment
            totals[period.category] += max((end - period.started_at).total_seconds(), 0.0)
    return {kind: int(value) for kind, value in totals.items()}


def of_task(task: Task, *, now: datetime | None = None) -> dict[str, int]:
    return seconds_by_kind(task.periods.all(), now=now)
