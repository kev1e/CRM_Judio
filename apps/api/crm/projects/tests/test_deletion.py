"""Deleting projects, departments and employees for good (owner's decision D043)."""

import pytest
from rest_framework.test import APIClient

from crm.access import services as access
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.conftest import STRONG_PASSWORD, Employee
from crm.identity import users
from crm.identity.models import User
from crm.organization import services as org
from crm.organization.models import (
    CompanyHead,
    Department,
    DepartmentManager,
    DepartmentMembership,
)
from crm.projects import services
from crm.projects.models import Project, ProjectInvitation, ProjectMember, ProjectZone
from crm.request_templates import services as templates
from crm.request_templates.models import TemplateDepartment
from crm.tasks import policy
from crm.tasks import services as tasks
from crm.tasks.models import Task
from crm.tasks.tests.test_tasks import World, make_task, uid, world  # noqa: F401
from crm.tasks.tests.test_tasks_api import call, sign_in

pytestmark = pytest.mark.django_db


def client_of(actor: Actor) -> APIClient:
    assert actor.user is not None
    assert actor.user.telegram_user_id is not None
    return sign_in(
        Employee(
            user=actor.user, password=STRONG_PASSWORD, telegram_user_id=actor.user.telegram_user_id
        )
    )


def sales_project(world: World) -> Project:  # noqa: F811
    project = services.create_project(
        actor=world.olga, name="Запуск продукта", department_ids=[world.sales.pk]
    )
    services.add_participant(
        actor=world.olga,
        project_id=project.pk,
        user_id=uid(world.anna),
        department_id=world.sales.pk,
    )
    return project


# --- Projects ---------------------------------------------------------------


def test_deleted_project_is_gone_and_its_tasks_stay(world: World) -> None:  # noqa: F811
    project = sales_project(world)
    services.add_participant(
        actor=world.olga,
        project_id=project.pk,
        user_id=uid(world.vera),
        department_id=world.support.pk,
    )
    zone = services.create_zone(actor=world.olga, project_id=project.pk, name="Дизайн")
    services.put_into_zone(
        actor=world.olga, project_id=project.pk, zone_id=zone.pk, user_id=uid(world.anna)
    )
    task = tasks.create_task(
        actor=world.olga,
        title="Лендинг",
        department_id=world.sales.pk,
        assignee_id=uid(world.anna),
        project_id=project.pk,
    )
    assert ProjectInvitation.objects.count() == 1

    services.delete_project(actor=world.olga, project_id=project.pk)

    assert not Project.objects.exists()
    assert not ProjectMember.objects.exists()
    assert not ProjectInvitation.objects.exists()
    assert not ProjectZone.objects.exists()
    kept = Task.objects.get(pk=task.pk)
    assert kept.project is None
    assert policy.readable(world.anna).filter(pk=task.pk).exists()
    event = AuditEvent.objects.get(action="project.deleted")
    assert event.entity_id == str(project.pk)
    assert event.metadata["name"] == "Запуск продукта"
    assert event.metadata["tasks_detached"] == 1
    # The name is free again.
    services.create_project(
        actor=world.olga, name="Запуск продукта", department_ids=[world.sales.pk]
    )


def test_only_who_runs_the_project_deletes_it(world: World) -> None:  # noqa: F811
    project = sales_project(world)
    with pytest.raises(PermissionDeniedError):
        services.delete_project(actor=world.anna, project_id=project.pk)  # a participant
    # Somebody outside the project cannot even see it: the read-only superuser,
    # the manager of another department.
    for outsider in (world.zoya, world.pavel):
        with pytest.raises(DomainError) as error:
            services.delete_project(actor=outsider, project_id=project.pk)
        assert error.value.code == "project_not_found"
    assert Project.objects.filter(pk=project.pk).exists()
    services.delete_project(actor=world.admin, project_id=project.pk)
    assert not Project.objects.exists()


def test_api_deletes_a_project(world: World) -> None:  # noqa: F811
    project = sales_project(world)
    path = f"/api/v1/projects/{project.pk}"
    assert call(client_of(world.anna), "delete", path).status_code == 403
    assert call(client_of(world.pavel), "delete", path).status_code == 404
    assert call(client_of(world.olga), "delete", path).status_code == 204
    assert call(client_of(world.olga), "delete", path).status_code == 404
    assert call(client_of(world.olga), "get", "/api/v1/projects").json()["results"] == []


# --- Departments ------------------------------------------------------------


def test_empty_department_is_deleted_and_its_people_stay(world: World) -> None:  # noqa: F811
    marketing = org.create_department(actor=world.admin, name="Маркетинг")
    # Boris: Sales (primary) and Marketing. Vera moves her primary one to Marketing.
    org.add_member(actor=world.admin, department_id=marketing.pk, user_id=uid(world.boris))
    org.add_member(actor=world.admin, department_id=marketing.pk, user_id=uid(world.vera))
    org.set_primary_department(
        actor=world.admin, user_id=uid(world.vera), department_id=marketing.pk
    )
    org.add_manager(actor=world.admin, department_id=marketing.pk, user_id=uid(world.boris))
    template = templates.create_template(actor=world.admin, name="Заявка")
    templates.set_departments(
        actor=world.admin, template_id=template.pk, department_ids=[marketing.pk, world.sales.pk]
    )
    # Vera takes part in a Sales project on behalf of Marketing.
    project = sales_project(world)
    ProjectMember.objects.create(
        project=project,
        user_id=uid(world.vera),
        participation_department=marketing,
        added_by_id=uid(world.olga),
    )
    version = User.objects.get(pk=uid(world.boris)).permissions_version

    org.delete_department(actor=world.admin, department_id=marketing.pk)

    assert not Department.objects.filter(pk=marketing.pk).exists()
    assert not DepartmentManager.objects.filter(user_id=uid(world.boris)).exists()
    assert not access.managed_department_ids(User.objects.get(pk=uid(world.boris)))
    assert (
        not User.objects.get(pk=uid(world.boris))
        .role_links.filter(role__key="department_manager")
        .exists()
    )
    assert User.objects.get(pk=uid(world.boris)).permissions_version > version
    # Vera's remaining department became her primary one.
    assert DepartmentMembership.objects.get(user_id=uid(world.vera)).is_primary
    assert DepartmentMembership.objects.get(user_id=uid(world.vera)).department == world.support
    assert DepartmentMembership.objects.get(user_id=uid(world.boris)).department == world.sales
    assert [link.department for link in TemplateDepartment.objects.all()] == [world.sales]
    assert not ProjectMember.objects.filter(user_id=uid(world.vera)).exists()
    assert ProjectMember.objects.filter(user_id=uid(world.anna)).exists()
    event = AuditEvent.objects.get(action="department.deleted")
    assert event.metadata["name"] == "Маркетинг"
    assert event.metadata["members_released"] == 2
    # The name is free again.
    org.create_department(actor=world.admin, name="Маркетинг")


def test_department_with_work_needs_an_heir(world: World) -> None:  # noqa: F811
    task = make_task(world)
    project = sales_project(world)
    with pytest.raises(DomainError) as error:
        org.delete_department(actor=world.admin, department_id=world.sales.pk)
    assert error.value.code == "department_not_empty"
    assert error.value.details == {"tasks": "1", "projects": "0"}
    with pytest.raises(DomainError) as error:
        org.delete_department(
            actor=world.admin, department_id=world.sales.pk, transfer_to=world.sales.pk
        )
    assert error.value.code == "invalid_transfer"
    assert not policy.readable(world.pavel).filter(pk=task.pk).exists()

    org.delete_department(
        actor=world.admin, department_id=world.sales.pk, transfer_to=world.support.pk
    )

    assert not Department.objects.filter(pk=world.sales.pk).exists()
    assert Task.objects.get(pk=task.pk).responsible_department == world.support
    # D056: a project has no main department; the deleted one simply left it.
    assert not Project.objects.get(pk=project.pk).departments.exists()
    # The new department's manager now sees the task; the old one no longer manages.
    assert policy.readable(world.pavel).filter(pk=task.pk).exists()
    # Olga set the task, so she still reads it (D051) — and manages it no more.
    assert policy.readable(world.olga).filter(pk=task.pk).exists()
    assert not policy.allowed(world.olga, "task.priority", Task.objects.get(pk=task.pk))
    assert policy.readable(world.anna).filter(pk=task.pk).exists()  # still her task
    assert not DepartmentMembership.objects.filter(user_id=uid(world.anna)).exists()
    # Anna took part on behalf of Sales, which is gone.
    assert not ProjectMember.objects.filter(project=project).exists()
    event = AuditEvent.objects.get(action="department.deleted")
    assert event.metadata["transferred_to"] == str(world.support.pk)
    assert event.metadata["tasks_moved"] == 1


def test_only_the_administrator_deletes_a_department(world: World) -> None:  # noqa: F811
    for actor in (world.olga, world.anna, world.zoya):
        with pytest.raises(PermissionDeniedError):
            org.delete_department(actor=actor, department_id=world.sales.pk)
    path = f"/api/v1/departments/{world.sales.pk}"
    assert call(client_of(world.olga), "delete", path).status_code == 403
    assert call(client_of(world.anna), "delete", path).status_code in (403, 404)
    assert Department.objects.filter(pk=world.sales.pk).exists()


# --- Employees --------------------------------------------------------------


def test_deleted_employee_disappears_but_history_keeps_the_name(world: World) -> None:  # noqa: F811
    task = make_task(world)  # Anna's open task
    project = sales_project(world)
    assert world.anna.user is not None
    head = CompanyHead.objects.get_or_create(pk=CompanyHead.SINGLETON_ID)[0]
    head.user = world.anna.user
    head.save()
    former_login = world.anna.user.crm_login

    users.delete_user(actor=world.admin, user=world.anna.user)

    anna = User.objects.get(pk=uid(world.anna))
    assert anna.deleted_at is not None
    assert not anna.is_active
    assert anna.crm_login != former_login
    assert anna.telegram_user_id is None
    assert anna.email is None
    assert not anna.has_usable_password()
    assert anna.display_name  # old tasks and comments still name her
    assert not DepartmentMembership.objects.filter(user=anna).exists()
    assert not ProjectMember.objects.filter(project=project).exists()
    assert CompanyHead.objects.get().user is None
    assert not users.list_users(actor=world.admin).filter(pk=anna.pk).exists()
    # Her open task went to the designated manager, as on deactivation.
    assert Task.objects.get(pk=task.pk).assignee_id == uid(world.olga)
    assert Task.objects.get(pk=task.pk).author_id == uid(world.olga)
    event = AuditEvent.objects.get(action="user.deleted")
    assert event.metadata["former_login"] == former_login
    # Nothing brings the account back.
    with pytest.raises(DomainError) as error:
        org.add_member(actor=world.admin, department_id=world.sales.pk, user_id=anna.pk)
    assert error.value.code == "user_inactive"
    # Deleting twice changes nothing.
    users.delete_user(actor=world.admin, user=anna)
    assert AuditEvent.objects.filter(action="user.deleted").count() == 1


def test_deleted_manager_stops_managing(world: World) -> None:  # noqa: F811
    assert world.pavel.user is not None
    users.delete_user(actor=world.admin, user=world.pavel.user)
    assert not DepartmentManager.objects.filter(user_id=uid(world.pavel)).exists()
    assert not world.pavel.user.role_links.exists()
    assert AuditEvent.objects.filter(action="role.revoked", entity_id=str(uid(world.pavel)))


def test_who_may_not_be_deleted(world: World) -> None:  # noqa: F811
    assert world.admin.user is not None
    assert world.anna.user is not None
    assert world.olga.user is not None
    with pytest.raises(DomainError) as error:
        users.delete_user(actor=world.admin, user=world.admin.user)
    assert error.value.code == "cannot_delete_self"
    for actor in (world.olga, world.zoya, world.boris):
        with pytest.raises(PermissionDeniedError):
            users.delete_user(actor=actor, user=world.anna.user)
    # Olga is the only manager of Sales and has an open task: nobody to take it.
    make_task(world, assignee=world.olga)
    with pytest.raises(DomainError) as error:
        users.delete_user(actor=world.admin, user=world.olga.user)
    assert error.value.code == "handover_target_missing"
    assert User.objects.get(pk=uid(world.olga)).is_active
    assert User.objects.get(pk=uid(world.olga)).deleted_at is None


def test_api_deletes_an_employee(world: World) -> None:  # noqa: F811
    path = f"/api/v1/users/{uid(world.boris)}"
    assert call(client_of(world.olga), "delete", path).status_code == 403
    assert User.objects.get(pk=uid(world.boris)).deleted_at is None
    assert world.boris.user is not None
    users.delete_user(actor=world.admin, user=world.boris.user)
    # A deleted account does not exist for the API any more.
    assert call(client_of(world.olga), "delete", path).status_code == 404
    listed = call(client_of(world.olga), "get", "/api/v1/users").json()["results"]
    assert str(uid(world.boris)) not in {row["id"] for row in listed}
