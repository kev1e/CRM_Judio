"""The time counter of a task and the statistics of employees."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from unittest import mock

import pytest
from django.utils import timezone

from crm.common.actors import Actor
from crm.conftest import STRONG_PASSWORD, Employee
from crm.organization import services as org
from crm.tasks import services, statistics, timeline, workflow
from crm.tasks.models import StatusPeriod, Task, TaskStatus
from crm.tasks.tests.test_tasks import World, make_task, uid, world  # noqa: F401
from crm.tasks.tests.test_tasks_api import call, sign_in

pytestmark = pytest.mark.django_db

START = timezone.now().replace(microsecond=0) - timedelta(days=30)
HOUR = 3600


@contextmanager
def freeze_time(moment: datetime) -> Iterator[None]:
    """The clock of the application stands at `moment` inside the block."""
    with mock.patch("django.utils.timezone.now", return_value=moment):
        yield


def status(name: str) -> TaskStatus:
    return TaskStatus.objects.get(name=name)


def move(actor: Actor, task: Task, name: str) -> None:
    services.change_status(actor=actor, task_id=task.pk, status_id=status(name).pk)


def of(world: World, viewer: Actor, who: Actor) -> statistics.EmployeeStatistics:  # noqa: F811
    return next(row for row in statistics.for_employees(viewer) if row.user == who.user)


def periods(task: Task) -> list[tuple[str, str, bool]]:
    return [
        (p.status.name, p.assignee.crm_login, p.ended_at is None)
        for p in StatusPeriod.objects.filter(task=task).select_related("status", "assignee")
    ]


# --- The counter of a task ---------------------------------------------------


def test_a_task_counts_its_time_before_work_and_in_work(world: World) -> None:  # noqa: F811
    with freeze_time(START):
        task = make_task(world)  # Sales, Anna, "Нужно сделать"
    with freeze_time(START + timedelta(hours=2)):
        move(world.anna, task, "В работе")
    with freeze_time(START + timedelta(hours=7)):
        move(world.anna, task, "Готово")

    with freeze_time(START + timedelta(days=3)):
        spent = timeline.of_task(task)

    # Two hours waiting, five in work; the time after completion is not counted.
    assert spent == {"new": 2 * HOUR, "active": 5 * HOUR}
    assert periods(task) == [
        ("Нужно сделать", "anna", False),
        ("В работе", "anna", False),
        ("Готово", "anna", True),
    ]


def test_an_open_period_runs_until_now(world: World) -> None:  # noqa: F811
    with freeze_time(START):
        task = make_task(world)
    with freeze_time(START + timedelta(hours=3)):
        assert timeline.of_task(task) == {"new": 3 * HOUR, "active": 0}


def test_reassignment_splits_the_time_between_people(world: World) -> None:  # noqa: F811
    with freeze_time(START):
        task = make_task(world)
    with freeze_time(START + timedelta(hours=1)):
        move(world.anna, task, "В работе")
    with freeze_time(START + timedelta(hours=3)):
        services.reassign(actor=world.olga, task_id=task.pk, assignee_id=uid(world.boris))
    with freeze_time(START + timedelta(hours=9)):
        move(world.boris, task, "Готово")

        anna, boris = of(world, world.olga, world.anna), of(world, world.olga, world.boris)
        # The task itself: one hour waiting, eight in work, whoever held it.
        assert timeline.of_task(task) == {"new": HOUR, "active": 8 * HOUR}

    assert (anna.seconds_waiting, anna.seconds_in_work) == (HOUR, 2 * HOUR)
    assert (boris.seconds_waiting, boris.seconds_in_work) == (0, 6 * HOUR)
    # The finished task is Boris's result, not Anna's.
    assert (anna.completed, boris.completed) == (0, 1)


def test_archive_and_trash_stop_the_counter(world: World) -> None:  # noqa: F811
    with freeze_time(START):
        task = make_task(world)
    with freeze_time(START + timedelta(hours=1)):
        services.archive_task(actor=world.olga, task_id=task.pk)
    with freeze_time(START + timedelta(hours=11)):
        services.reopen_task(actor=world.olga, task_id=task.pk)
    with freeze_time(START + timedelta(hours=12)):
        services.trash_task(actor=world.olga, task_id=task.pk)
    with freeze_time(START + timedelta(hours=20)):
        services.restore_task(actor=world.olga, task_id=task.pk)
    with freeze_time(START + timedelta(hours=21)):
        # One hour before the archive, one between, one after the trash.
        assert timeline.of_task(task)["new"] == 3 * HOUR
        assert StatusPeriod.objects.filter(task=task, ended_at__isnull=True).count() == 1


def test_retiring_a_status_moves_the_counter_with_the_tasks(world: World) -> None:  # noqa: F811
    with freeze_time(START):
        task = make_task(world)
        review = workflow.create_status(actor=world.admin, name="Проверка", category="active")
    with freeze_time(START + timedelta(hours=1)):
        move(world.anna, task, "В работе")
    with freeze_time(START + timedelta(hours=2)):
        workflow.retire_status(
            actor=world.admin, status_id=status("В работе").pk, replacement_id=review.pk
        )
    with freeze_time(START + timedelta(hours=5)):
        assert timeline.of_task(task) == {"new": HOUR, "active": 4 * HOUR}
        assert periods(task)[-1] == ("Проверка", "anna", True)


# --- Statistics ---------------------------------------------------------------


def test_counts_of_done_cancelled_and_current_tasks(world: World) -> None:  # noqa: F811
    done, cancelled, working, waiting, trashed = (make_task(world) for _ in range(5))
    for task in (done, working):
        move(world.anna, task, "В работе")
    move(world.anna, done, "Готово")
    services.change_status(actor=world.olga, task_id=cancelled.pk, status_id=status("Отменено").pk)
    services.trash_task(actor=world.olga, task_id=trashed.pk)
    assert waiting.status.name == "Нужно сделать"

    row = of(world, world.anna, world.anna)

    assert (row.completed, row.cancelled, row.in_work, row.waiting) == (1, 1, 1, 1)


def test_a_completed_task_stays_counted_after_it_is_archived(world: World) -> None:  # noqa: F811
    task = make_task(world)
    move(world.anna, task, "В работе")
    move(world.anna, task, "Готово")
    services.archive_task(actor=world.olga, task_id=task.pk)

    assert of(world, world.anna, world.anna).completed == 1


def test_who_sees_whose_statistics(world: World) -> None:  # noqa: F811
    def seen(viewer: Actor) -> set[str]:
        return {row.user.crm_login for row in statistics.for_employees(viewer)}

    # An employee: only themselves.
    assert seen(world.anna) == {"anna"}
    assert seen(world.boris) == {"boris"}
    # A manager: the employees of the managed department (and themselves).
    assert seen(world.olga) == {"olga", "anna", "boris"}
    assert seen(world.pavel) == {"pavel", "vera", "zoya"}
    # The administrator: everybody (D042).
    assert {"anna", "boris", "vera", "olga", "pavel", "zoya"} <= seen(world.admin)
    # The read-only superuser lists no accounts: only themselves.
    assert seen(world.zoya) == {"zoya"}
    assert statistics.for_employees(Actor.system("worker")) == []


def test_a_manager_sees_only_the_work_done_in_their_departments(world: World) -> None:  # noqa: F811
    # Boris also works in Support; Pavel manages Support, Olga manages Sales.
    org.add_member(actor=world.admin, department_id=world.support.pk, user_id=uid(world.boris))
    in_sales = make_task(world, assignee=world.boris)
    in_support = services.create_task(
        actor=world.pavel,
        title="Ответить клиенту",
        department_id=world.support.pk,
        assignee_id=uid(world.boris),
    )
    for task in (in_sales, in_support):
        move(world.boris, task, "В работе")
        move(world.boris, task, "Готово")

    assert of(world, world.boris, world.boris).completed == 2  # his own view: everything
    assert of(world, world.olga, world.boris).completed == 1  # Sales only
    assert of(world, world.pavel, world.boris).completed == 1  # Support only
    assert of(world, world.admin, world.boris).completed == 2


def test_statistics_over_http(world: World) -> None:  # noqa: F811
    def client(actor: Actor):  # type: ignore[no-untyped-def]
        assert actor.user is not None
        assert actor.user.telegram_user_id is not None
        return sign_in(
            Employee(
                user=actor.user,
                password=STRONG_PASSWORD,
                telegram_user_id=actor.user.telegram_user_id,
            )
        )

    with freeze_time(START):
        task = make_task(world)
    with freeze_time(START + timedelta(hours=4)):
        move(world.anna, task, "В работе")
    with freeze_time(START + timedelta(hours=10)):
        move(world.anna, task, "Готово")

    assert call(client(world.anna), "get", "/api/v1/statistics/employees").json()["results"] == [
        {
            "user": {"id": str(uid(world.anna)), "name": world.anna.user.display_name},  # type: ignore[union-attr]
            "completed": 1,
            "cancelled": 0,
            "waiting": 0,
            "in_work": 0,
            "waiting_seconds": 4 * HOUR,
            "in_work_seconds": 6 * HOUR,
            "average_waiting_seconds": 4 * HOUR,
            "average_in_work_seconds": 6 * HOUR,
        }
    ]
    olga = client(world.olga)
    listed = olga.get("/api/v1/statistics/employees").json()
    assert {row["user"]["name"] for row in listed["results"]} == {
        actor.user.display_name  # type: ignore[union-attr]
        for actor in (world.olga, world.anna, world.boris)
    }
    assert listed["counted_since"] is not None
    # The task's own counter is part of the task.
    assert olga.get(f"/api/v1/tasks/{task.pk}").json()["time"] == {
        "waiting_seconds": 4 * HOUR,
        "in_work_seconds": 6 * HOUR,
    }
    # Boris, a colleague, sees neither Anna's line nor her task.
    boris = client(world.boris)
    assert [
        row["user"]["name"] for row in boris.get("/api/v1/statistics/employees").json()["results"]
    ] == [
        world.boris.user.display_name  # type: ignore[union-attr]
    ]
    assert boris.get(f"/api/v1/tasks/{task.pk}").status_code == 404
