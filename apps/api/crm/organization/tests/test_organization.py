"""S2: departments, memberships, managers and the reach of a manager's rights
(Q01, Q08, D018, D020)."""

from collections.abc import Callable
from uuid import uuid4

import pytest
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from crm.access import services as access
from crm.access.models import Role
from crm.access.permissions import (
    ADMINISTRATOR_GRANTS,
    BASELINE_GRANTS,
    DEPARTMENT_MANAGER_GRANTS,
    DEPARTMENT_MANAGER_ROLE_KEY,
)
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.conftest import STRONG_PASSWORD, Employee, EmployeeFactory, UserFactory
from crm.identity import auth, enrollment, users
from crm.identity.models import LoginChallenge, User
from crm.organization import services as org
from crm.organization.models import Department, DepartmentManager, DepartmentMembership

pytestmark = pytest.mark.django_db

ORIGIN = "http://127.0.0.1:3000"


@pytest.fixture
def sales(admin_actor: Actor) -> Department:
    return org.create_department(actor=admin_actor, name="Продажи")


@pytest.fixture
def support(admin_actor: Actor) -> Department:
    return org.create_department(actor=admin_actor, name="Поддержка")


@pytest.fixture
def manager(make_employee: EmployeeFactory, admin_actor: Actor, sales: Department) -> Employee:
    """Manages Sales (and belongs to it)."""
    boss = make_employee("olga.manager")
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=boss.user.pk)
    org.add_manager(actor=admin_actor, department_id=sales.pk, user_id=boss.user.pk)
    return boss


def holds_manager_role(user: User) -> bool:
    return user.role_links.filter(role__key=DEPARTMENT_MANAGER_ROLE_KEY).exists()


def sign_in(employee: Employee) -> APIClient:
    client = APIClient()
    client.post(
        "/api/v1/auth/login",
        {"login": employee.user.crm_login, "password": STRONG_PASSWORD},
        format="json",
        headers={"Origin": ORIGIN},
    )
    challenge = LoginChallenge.objects.filter(user=employee.user).latest("created_at")
    auth.decide_challenge(
        challenge_id=challenge.pk, telegram_user_id=employee.telegram_user_id, approve=True
    )
    assert (
        client.post("/api/v1/auth/login/complete", headers={"Origin": ORIGIN}).json()["state"]
        == "authenticated"
    )
    return client


def call(client: APIClient, method: str, path: str, data: object = None):  # type: ignore[no-untyped-def]
    return getattr(client, method)(path, data, format="json", headers={"Origin": ORIGIN})


# --- Catalogue --------------------------------------------------------------


def test_built_in_roles_match_the_catalogue(administrator: User, manager: Employee) -> None:
    assert access.effective_grants(administrator) == {**BASELINE_GRANTS, **ADMINISTRATOR_GRANTS}
    assert access.effective_grants(manager.user) == {
        **DEPARTMENT_MANAGER_GRANTS,
        "structure.read": BASELINE_GRANTS["structure.read"],
        "dayoff.read": BASELINE_GRANTS["dayoff.read"],
    }
    # A manager configures nothing company-wide and cannot touch roles.
    assert "department.manage" not in DEPARTMENT_MANAGER_GRANTS
    assert not any(code.startswith("role.") for code in DEPARTMENT_MANAGER_GRANTS)


# --- Departments ------------------------------------------------------------


def test_department_names_are_unique_ignoring_case(admin_actor: Actor, sales: Department) -> None:
    with pytest.raises(DomainError) as error:
        org.create_department(actor=admin_actor, name="  продажи ")

    assert error.value.code == "department_name_taken"
    with pytest.raises(DomainError):
        org.create_department(actor=admin_actor, name="   ")
    assert AuditEvent.objects.filter(action="department.created").count() == 1


def test_rename_is_audited_with_both_names(admin_actor: Actor, sales: Department) -> None:
    org.rename_department(actor=admin_actor, department_id=sales.pk, name="Отдел продаж")

    event = AuditEvent.objects.get(action="department.renamed")
    assert event.metadata == {"before": "Продажи", "after": "Отдел продаж"}


@pytest.mark.parametrize(
    "change",
    [
        lambda a, d, u: org.create_department(actor=a, name="Новый"),
        lambda a, d, u: org.rename_department(actor=a, department_id=d.pk, name="Другое"),
        lambda a, d, u: org.set_department_active(actor=a, department_id=d.pk, active=False),
        lambda a, d, u: org.set_primary_department(actor=a, user_id=u.pk, department_id=d.pk),
        lambda a, d, u: org.add_manager(actor=a, department_id=d.pk, user_id=u.pk),
        lambda a, d, u: org.remove_manager(actor=a, department_id=d.pk, user_id=u.pk),
    ],
)
def test_only_an_administrator_changes_the_organization(
    change: Callable[[Actor, Department, User], object],
    sales: Department,
    manager: Employee,
    employee: Employee,
) -> None:
    # The department's own manager fills it with employees (D055) and changes nothing else.
    before = (
        DepartmentMembership.objects.count(),
        DepartmentManager.objects.count(),
        Department.objects.count(),
    )
    for actor in (
        Actor.for_user(manager.user),
        Actor.for_user(employee.user),
        Actor.system("worker"),
        Actor.cli("os:root"),
    ):
        with pytest.raises(PermissionDeniedError):
            change(actor, sales, employee.user)

    sales.refresh_from_db()
    assert sales.is_active
    assert sales.name == "Продажи"
    assert before == (
        DepartmentMembership.objects.count(),
        DepartmentManager.objects.count(),
        Department.objects.count(),
    )


# --- Memberships and the primary department (Q01) ---------------------------


def test_first_department_becomes_primary_and_later_ones_do_not(
    admin_actor: Actor, sales: Department, support: Department, employee: Employee
) -> None:
    first = org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    second = org.add_member(actor=admin_actor, department_id=support.pk, user_id=employee.user.pk)
    again = org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)

    assert (first.is_primary, second.is_primary) == (True, False)
    assert again.pk == first.pk
    assert DepartmentMembership.objects.filter(user=employee.user).count() == 2


def test_primary_department_moves_only_by_an_explicit_audited_action(
    admin_actor: Actor, sales: Department, support: Department, employee: Employee
) -> None:
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    org.add_member(actor=admin_actor, department_id=support.pk, user_id=employee.user.pk)

    org.set_primary_department(
        actor=admin_actor, user_id=employee.user.pk, department_id=support.pk
    )

    primary = DepartmentMembership.objects.get(user=employee.user, is_primary=True)
    assert primary.department == support
    event = AuditEvent.objects.get(action="department.primary_changed")
    assert event.metadata == {"before": str(sales.pk), "after": str(support.pk)}


def test_primary_must_be_one_of_the_employees_departments(
    admin_actor: Actor, sales: Department, support: Department, employee: Employee
) -> None:
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)

    with pytest.raises(DomainError) as error:
        org.set_primary_department(
            actor=admin_actor, user_id=employee.user.pk, department_id=support.pk
        )

    assert error.value.code == "not_a_member"


def test_primary_department_is_never_replaced_silently(
    admin_actor: Actor, sales: Department, support: Department, employee: Employee
) -> None:
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    org.add_member(actor=admin_actor, department_id=support.pk, user_id=employee.user.pk)

    with pytest.raises(DomainError) as error:
        org.remove_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    assert error.value.code == "primary_department_required"

    # The only department may be left; the employee then has none.
    assert org.remove_member(actor=admin_actor, department_id=support.pk, user_id=employee.user.pk)
    assert org.remove_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    assert not org.remove_member(
        actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk
    )


def test_database_allows_one_primary_department_per_employee(
    admin_actor: Actor, sales: Department, support: Department, employee: Employee
) -> None:
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)

    with pytest.raises(IntegrityError), transaction.atomic():
        DepartmentMembership.objects.create(user=employee.user, department=support, is_primary=True)


def test_closed_department_and_deactivated_employee_take_no_new_links(
    admin_actor: Actor, sales: Department, support: Department, employee: Employee
) -> None:
    org.set_department_active(actor=admin_actor, department_id=support.pk, active=False)
    with pytest.raises(DomainError) as closed:
        org.add_member(actor=admin_actor, department_id=support.pk, user_id=employee.user.pk)
    assert closed.value.code == "department_closed"

    users.deactivate_user(actor=admin_actor, user=employee.user)
    for attempt in (org.add_member, org.add_manager):
        with pytest.raises(DomainError) as inactive:
            attempt(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
        assert inactive.value.code == "user_inactive"


def test_department_cannot_be_closed_while_it_is_somebodys_primary(
    admin_actor: Actor, sales: Department, employee: Employee
) -> None:
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)

    with pytest.raises(DomainError) as error:
        org.set_department_active(actor=admin_actor, department_id=sales.pk, active=False)

    assert error.value.code == "department_is_primary"
    sales.refresh_from_db()
    assert sales.is_active


# --- Managers (Q08) ---------------------------------------------------------


def test_first_manager_is_designated_and_the_designation_moves_explicitly(
    admin_actor: Actor, sales: Department, manager: Employee, employee: Employee
) -> None:
    first = DepartmentManager.objects.get(department=sales, user=manager.user)
    second = org.add_manager(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    assert (first.is_designated, second.is_designated) == (True, False)

    org.add_manager(
        actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk, designated=True
    )

    designated = DepartmentManager.objects.filter(department=sales, is_designated=True)
    assert [link.user for link in designated] == [employee.user]


def test_designated_manager_is_never_dropped_silently(
    admin_actor: Actor, sales: Department, manager: Employee, employee: Employee
) -> None:
    org.add_manager(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)

    with pytest.raises(DomainError) as error:
        org.remove_manager(actor=admin_actor, department_id=sales.pk, user_id=manager.user.pk)
    assert error.value.code == "designated_manager_required"

    assert org.remove_manager(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    # The last manager may go; the department then has none.
    assert org.remove_manager(actor=admin_actor, department_id=sales.pk, user_id=manager.user.pk)


def test_database_allows_one_designated_manager_per_department(
    sales: Department, manager: Employee, employee: Employee
) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        DepartmentManager.objects.create(department=sales, user=employee.user, is_designated=True)


def test_manager_role_follows_the_fact_of_managing(
    admin_actor: Actor, sales: Department, support: Department, employee: Employee
) -> None:
    assert not holds_manager_role(employee.user)

    org.add_manager(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    org.add_manager(actor=admin_actor, department_id=support.pk, user_id=employee.user.pk)
    assert holds_manager_role(employee.user)

    org.remove_manager(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    assert holds_manager_role(employee.user)  # still manages Support

    org.remove_manager(actor=admin_actor, department_id=support.pk, user_id=employee.user.pk)
    assert not holds_manager_role(employee.user)
    assert access.effective_grants(employee.user) == BASELINE_GRANTS


def test_belonging_to_a_department_gives_no_rights(
    admin_actor: Actor, sales: Department, employee: Employee
) -> None:
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)

    assert access.effective_grants(employee.user) == BASELINE_GRANTS
    with pytest.raises(PermissionDeniedError):
        org.visible_departments(actor=Actor.for_user(employee.user))


# --- The reach of a manager's rights ----------------------------------------


def test_managed_scope_is_exactly_the_managed_departments(
    manager: Employee, sales: Department, support: Department
) -> None:
    actor = Actor.for_user(manager.user)

    scope = access.department_scope(actor, "user.read")

    assert not scope.company
    assert scope.department_ids == frozenset({sales.pk})
    assert scope.covers(sales.pk)
    assert not scope.covers(support.pk)
    assert not scope.covers(None)
    access.require_in_department(actor, "user.read", sales.pk)
    with pytest.raises(PermissionDeniedError):
        access.require_in_department(actor, "user.read", support.pk)


def test_manager_sees_only_managed_departments_and_their_people(
    admin_actor: Actor,
    manager: Employee,
    sales: Department,
    support: Department,
    make_employee: EmployeeFactory,
) -> None:
    in_sales = make_employee("in.sales")
    in_support = make_employee("in.support")
    in_both = make_employee("in.both")
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=in_sales.user.pk)
    org.add_member(actor=admin_actor, department_id=support.pk, user_id=in_support.user.pk)
    org.add_member(actor=admin_actor, department_id=support.pk, user_id=in_both.user.pk)
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=in_both.user.pk)
    actor = Actor.for_user(manager.user)

    assert list(org.visible_departments(actor=actor)) == [sales]
    logins = set(users.list_users(actor=actor).values_list("crm_login", flat=True))
    assert logins == {"olga.manager", "in.sales", "in.both"}


def test_manager_creates_employees_only_in_a_managed_department(
    manager: Employee, sales: Department, support: Department
) -> None:
    actor = Actor.for_user(manager.user)

    created = users.provision_user(
        actor=actor, crm_login="new.seller", display_name="Новый продавец", department_id=sales.pk
    )

    membership = DepartmentMembership.objects.get(user=created.user)
    assert (membership.department, membership.is_primary) == (sales, True)
    for department_id in (support.pk, None, uuid4()):
        with pytest.raises(PermissionDeniedError):
            users.provision_user(
                actor=actor, crm_login="xx1", display_name="X", department_id=department_id
            )
    assert not User.objects.filter(crm_login="xx1").exists()


def test_manager_issues_binding_codes_only_for_their_people(
    admin_actor: Actor, manager: Employee, sales: Department, make_user: UserFactory
) -> None:
    actor = Actor.for_user(manager.user)
    own = users.provision_user(
        actor=actor, crm_login="own.one", display_name="Свой", department_id=sales.pk
    )
    stranger = make_user("stranger")

    assert users.reissue_binding_token(actor=actor, user=own.user).value
    with pytest.raises(PermissionDeniedError):
        enrollment.issue_token(actor=actor, user=stranger)


def test_manager_cannot_deactivate_or_promote(manager: Employee, admin_actor: Actor) -> None:
    actor = Actor.for_user(manager.user)
    seller = users.provision_user(
        actor=actor,
        crm_login="seller",
        display_name="S",
        department_id=next(iter(access.managed_department_ids(manager.user))),
    ).user

    with pytest.raises(PermissionDeniedError):
        users.deactivate_user(actor=actor, user=seller)
    with pytest.raises(PermissionDeniedError):
        access.assign_role(actor=actor, user=seller, role=Role.objects.get(key="administrator"))


def test_losing_the_department_removes_the_reach_at_once(
    admin_actor: Actor, manager: Employee, sales: Department
) -> None:
    # D020: no new login is needed for the change to apply.
    actor = Actor.for_user(manager.user)
    version = User.objects.get(pk=manager.user.pk).permissions_version
    assert users.list_users(actor=actor).exists()

    org.remove_manager(actor=admin_actor, department_id=sales.pk, user_id=manager.user.pk)

    with pytest.raises(PermissionDeniedError):
        users.list_users(actor=actor)
    assert User.objects.get(pk=manager.user.pk).permissions_version > version


def test_closed_department_gives_its_manager_no_reach(
    admin_actor: Actor, manager: Employee, sales: Department
) -> None:
    org.remove_member(actor=admin_actor, department_id=sales.pk, user_id=manager.user.pk)
    org.set_department_active(actor=admin_actor, department_id=sales.pk, active=False)

    assert access.managed_department_ids(manager.user) == frozenset()
    with pytest.raises(PermissionDeniedError):
        org.visible_departments(actor=Actor.for_user(manager.user))


def test_deactivated_manager_has_no_reach(
    admin_actor: Actor, manager: Employee, sales: Department
) -> None:
    users.deactivate_user(actor=admin_actor, user=manager.user)

    assert access.managed_department_ids(manager.user) == frozenset()
    assert not access.department_scope(Actor.for_user(manager.user), "user.read")


# --- HTTP -------------------------------------------------------------------


def test_departments_api_needs_a_session_and_rights(employee: Employee, sales: Department) -> None:
    assert APIClient().get("/api/v1/departments").status_code == 401

    client = sign_in(employee)
    assert client.get("/api/v1/departments").status_code == 403
    assert call(client, "post", "/api/v1/departments", {"name": "Свой отдел"}).status_code == 403
    assert not Department.objects.filter(name="Свой отдел").exists()


def test_administrator_manages_departments_over_http(
    administrator: User, employee: Employee
) -> None:
    User.objects.filter(pk=administrator.pk).update(
        telegram_user_id=424242, telegram_bound_at=administrator.created_at
    )
    client = sign_in(Employee(administrator, STRONG_PASSWORD, 424242))

    created = call(client, "post", "/api/v1/departments", {"name": "Продажи"})
    assert created.status_code == 201
    department_id = created.json()["id"]
    base = f"/api/v1/departments/{department_id}"

    member = call(client, "post", f"{base}/members", {"user_id": str(employee.user.pk)})
    assert member.json()["members"] == [
        {
            "id": str(employee.user.pk),
            "crm_login": "anna.petrova",
            "display_name": employee.user.display_name,
            "responsibility": "",
            "is_active": True,
            "is_primary": True,
        }
    ]
    boss = call(client, "post", f"{base}/managers", {"user_id": str(employee.user.pk)})
    assert boss.json()["managers"][0]["is_designated"] is True

    listed = client.get("/api/v1/users").json()["results"]
    anna = next(row for row in listed if row["crm_login"] == "anna.petrova")
    assert anna["departments"] == [
        {"id": department_id, "name": "Продажи", "is_primary": True, "is_manager": True}
    ]

    duplicate = call(client, "post", "/api/v1/departments", {"name": "продажи"})
    assert duplicate.status_code == 400
    assert duplicate.json()["error"]["code"] == "department_name_taken"
    renamed = call(client, "patch", base, {"name": "Отдел продаж"})
    assert renamed.json()["name"] == "Отдел продаж"
    closing = call(client, "patch", base, {"is_active": False})
    assert closing.json()["error"]["code"] == "department_is_primary"

    assert call(client, "delete", f"{base}/managers/{employee.user.pk}").json()["managers"] == []
    assert call(client, "delete", f"{base}/members/{employee.user.pk}").json()["members"] == []
    assert call(client, "patch", base, {"is_active": False}).json()["is_active"] is False
    unknown = call(client, "patch", f"/api/v1/departments/{uuid4()}", {"name": "X"})
    assert unknown.status_code == 404


def test_manager_over_http_sees_own_department_and_fills_only_it(
    manager: Employee, sales: Department, support: Department, employee: Employee
) -> None:
    client = sign_in(manager)

    listed = client.get("/api/v1/departments").json()["results"]
    assert [row["name"] for row in listed] == ["Продажи"]

    # A department outside the manager's reach does not exist for them...
    foreign = call(
        client,
        "post",
        f"/api/v1/departments/{support.pk}/members",
        {"user_id": str(employee.user.pk)},
    )
    assert foreign.status_code == 404
    # ...and their own they fill with employees (D055), but do not rename.
    own = call(
        client,
        "post",
        f"/api/v1/departments/{sales.pk}/members",
        {"user_id": str(employee.user.pk)},
    )
    assert own.status_code == 200
    assert DepartmentMembership.objects.filter(user=employee.user, department=sales).exists()
    renamed = call(client, "patch", f"/api/v1/departments/{sales.pk}", {"name": "Другое"})
    assert renamed.status_code == 403

    created = call(
        client,
        "post",
        "/api/v1/users",
        {"crm_login": "new.seller", "display_name": "Продавец", "department_id": str(sales.pk)},
    )
    assert created.status_code == 201
    elsewhere = call(
        client,
        "post",
        "/api/v1/users",
        {"crm_login": "xx1", "display_name": "X", "department_id": str(support.pk)},
    )
    assert elsewhere.status_code == 403


# --- Company structure: what each person answers for -------------------------


def test_administrator_writes_what_an_employee_answers_for(
    admin_actor: Actor, employee: Employee
) -> None:
    users.set_responsibility(
        actor=admin_actor, user=employee.user, text="  Ведёт   ключевых клиентов "
    )

    employee.user.refresh_from_db()
    assert employee.user.responsibility == "Ведёт ключевых клиентов"
    event = AuditEvent.objects.get(action="user.responsibility_changed")
    assert event.entity_id == str(employee.user.pk)
    assert event.metadata == {"before": "", "after": "Ведёт ключевых клиентов"}

    # Saving the same text again changes nothing and records nothing.
    users.set_responsibility(actor=admin_actor, user=employee.user, text="Ведёт ключевых клиентов")
    assert AuditEvent.objects.filter(action="user.responsibility_changed").count() == 1


def test_responsibility_is_limited_in_length(admin_actor: Actor, employee: Employee) -> None:
    with pytest.raises(DomainError) as refusal:
        users.set_responsibility(actor=admin_actor, user=employee.user, text="я" * 301)
    assert refusal.value.code == "invalid_responsibility"


def test_only_an_administrator_edits_responsibilities(
    manager: Employee, employee: Employee, admin_actor: Actor, sales: Department
) -> None:
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)

    # Neither the employee's own manager nor the employee themselves.
    for somebody in (manager, employee):
        with pytest.raises(PermissionDeniedError):
            users.set_responsibility(
                actor=Actor.for_user(somebody.user), user=employee.user, text="Всё"
            )
    employee.user.refresh_from_db()
    assert employee.user.responsibility == ""
    assert not AuditEvent.objects.filter(action="user.responsibility_changed").exists()


def test_structure_over_http(
    administrator: User,
    manager: Employee,
    employee: Employee,
    admin_actor: Actor,
    sales: Department,
    support: Department,
) -> None:
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=employee.user.pk)
    User.objects.filter(pk=administrator.pk).update(
        telegram_user_id=424242, telegram_bound_at=administrator.created_at
    )
    admin = sign_in(Employee(administrator, STRONG_PASSWORD, 424242))
    path = f"/api/v1/users/{employee.user.pk}"

    saved = call(admin, "patch", path, {"responsibility": "Обрабатывает входящие заявки"})
    assert saved.status_code == 200
    assert saved.json()["responsibility"] == "Обрабатывает входящие заявки"

    # The department shows it for members and managers alike.
    department = next(
        row
        for row in admin.get("/api/v1/departments").json()["results"]
        if row["id"] == str(sales.pk)
    )
    by_login = {row["crm_login"]: row for row in department["members"]}
    assert by_login[employee.user.crm_login]["responsibility"] == "Обрабатывает входящие заявки"
    assert department["managers"][0]["responsibility"] == ""

    too_long = call(admin, "patch", path, {"responsibility": "я" * 301})
    assert too_long.status_code == 400
    missing = call(
        admin, "patch", "/api/v1/users/019ab3c4-0000-7000-8000-000000000001", {"responsibility": ""}
    )
    assert missing.status_code == 404

    # The manager sees the structure of the managed department, read-only.
    boss = sign_in(manager)
    seen = boss.get("/api/v1/departments").json()["results"]
    assert [row["id"] for row in seen] == [str(sales.pk)]
    assert call(boss, "patch", path, {"responsibility": "Моё"}).status_code == 403

    # An ordinary employee has no access to it at all.
    staff = sign_in(employee)
    assert staff.get("/api/v1/departments").status_code == 403
    assert call(staff, "patch", path, {"responsibility": "Моё"}).status_code == 403

    employee.user.refresh_from_db()
    assert employee.user.responsibility == "Обрабатывает входящие заявки"


# --- The top of the company structure ---------------------------------------


def test_administrator_names_the_top_of_the_structure_and_attaches_an_account(
    admin_actor: Actor, employee: Employee
) -> None:
    assert org.company_head(actor=admin_actor).title == ""

    org.set_company_head(actor=admin_actor, title="  Директор ")
    head = org.company_head(actor=admin_actor)
    assert (head.title, head.user) == ("Директор", None)

    # The account is attached later and separately; the caption stays.
    org.set_company_head(actor=admin_actor, user_id=employee.user.pk)
    head = org.company_head(actor=admin_actor)
    assert (head.title, head.user) == ("Директор", employee.user)
    assert AuditEvent.objects.filter(action="structure.head_changed").count() == 2

    # Nothing changes — nothing is recorded.
    org.set_company_head(actor=admin_actor, title="Директор")
    assert AuditEvent.objects.filter(action="structure.head_changed").count() == 2

    org.set_company_head(actor=admin_actor, user_id=None)
    assert org.company_head(actor=admin_actor).user is None


def test_the_top_refuses_bad_values(
    admin_actor: Actor, make_user: UserFactory, administrator: User
) -> None:
    with pytest.raises(DomainError) as too_long:
        org.set_company_head(actor=admin_actor, title="я" * 151)
    assert too_long.value.code == "invalid_head_title"

    gone = make_user("gone.person")
    users.deactivate_user(actor=admin_actor, user=gone)
    with pytest.raises(DomainError) as inactive:
        org.set_company_head(actor=admin_actor, user_id=gone.pk)
    assert inactive.value.code == "user_inactive"
    assert not AuditEvent.objects.filter(action="structure.head_changed").exists()


def test_the_top_of_the_structure_over_http(
    administrator: User, manager: Employee, employee: Employee
) -> None:
    User.objects.filter(pk=administrator.pk).update(
        telegram_user_id=424242, telegram_bound_at=administrator.created_at
    )
    admin = sign_in(Employee(administrator, STRONG_PASSWORD, 424242))
    path = "/api/v1/structure/head"

    assert admin.get(path).json() == {"title": "", "user": None, "others": []}
    named = call(admin, "patch", path, {"title": "Директор"})
    assert named.status_code == 200
    attached = call(admin, "patch", path, {"user_id": str(manager.user.pk)}).json()
    assert attached["title"] == "Директор"
    assert attached["user"]["crm_login"] == manager.user.crm_login

    # A manager sees it and cannot change it; an employee sees nothing.
    boss = sign_in(manager)
    assert boss.get(path).json()["title"] == "Директор"
    assert call(boss, "patch", path, {"title": "Я"}).status_code == 403
    staff = sign_in(employee)
    assert staff.get(path).status_code == 403
    assert call(staff, "patch", path, {"title": "Я"}).status_code == 403

    assert call(admin, "patch", path, {"user_id": None}).json()["user"] is None


# --- The structure, for every employee (D044) --------------------------------


def test_every_employee_sees_the_whole_structure(
    admin_actor: Actor,
    make_employee: EmployeeFactory,
    make_user: UserFactory,
    sales: Department,
    support: Department,
    manager: Employee,
) -> None:
    anna = make_employee("anna")
    org.add_member(actor=admin_actor, department_id=support.pk, user_id=anna.user.pk)
    closed = org.create_department(actor=admin_actor, name="Закрытый")
    org.set_department_active(actor=admin_actor, department_id=closed.pk, active=False)
    loose = make_user("loose.person")
    gone = make_user("gone.person")
    users.deactivate_user(actor=admin_actor, user=gone)

    # Anna is an ordinary employee of Support and holds no role.
    found = org.structure(actor=Actor.for_user(anna.user))
    assert [department.name for department in found.departments] == ["Поддержка", "Продажи"]
    assert loose in found.unplaced
    assert gone not in found.unplaced
    assert anna.user not in found.unplaced
    assert manager.user not in found.unplaced

    body = sign_in(anna).get("/api/v1/structure").json()
    names = {d["name"]: d for d in body["departments"]}
    assert set(names) == {"Поддержка", "Продажи"}
    assert [m["display_name"] for m in names["Продажи"]["managers"]] == [manager.user.display_name]
    assert [m["id"] for m in names["Поддержка"]["members"]] == [str(anna.user.pk)]
    assert body["head"] == {"title": "", "user": None, "others": []}
    # Seeing the structure is all she got: the lists and the editing stay closed.
    client = sign_in(anna)
    assert client.get("/api/v1/departments").status_code == 403
    assert client.get("/api/v1/users").status_code == 403
    with pytest.raises(PermissionDeniedError):
        org.add_member(
            actor=Actor.for_user(anna.user), department_id=sales.pk, user_id=anna.user.pk
        )


def test_structure_is_closed_to_outsiders(
    admin_actor: Actor, make_employee: EmployeeFactory
) -> None:
    assert APIClient().get("/api/v1/structure").status_code in (401, 403)
    former = make_employee("former")
    users.deactivate_user(actor=admin_actor, user=former.user)
    with pytest.raises(PermissionDeniedError):
        org.structure(actor=Actor.for_user(former.user))
    with pytest.raises(PermissionDeniedError):
        org.structure(actor=Actor.system("worker"))


# --- The head of the company reads everything (D048) --------------------------


def test_head_of_the_company_reads_every_department_and_changes_nothing(
    admin_actor: Actor,
    make_employee: EmployeeFactory,
    sales: Department,
    support: Department,
    manager: Employee,
) -> None:
    from datetime import date
    from decimal import Decimal

    from crm.access.permissions import COMPANY_HEAD_GRANTS
    from crm.bonuses import services as bonuses
    from crm.projects import services as projects
    from crm.tasks import policy
    from crm.tasks import services as tasks

    anna = make_employee("anna")
    org.add_member(actor=admin_actor, department_id=sales.pk, user_id=anna.user.pk)
    head = make_employee("dima.head")  # in no department, holds no role
    actor = Actor.for_user(head.user)
    task = tasks.create_task(
        actor=Actor.for_user(manager.user),
        title="Отчёт",
        department_id=sales.pk,
        assignee_id=anna.user.pk,
    )
    project = projects.create_project(actor=admin_actor, name="Сайт", department_ids=[support.pk])
    bonuses.award(
        actor=admin_actor,
        employee_id=anna.user.pk,
        awarded_on=date(2026, 11, 20),
        reason="За отчёт",
        amount=Decimal(100),
        currency="RUB",
    )
    assert not policy.readable(actor).exists()
    assert not projects.visible_projects(actor).exists()

    org.set_company_head(actor=admin_actor, user_id=head.user.pk)

    assert access.effective_grants(head.user) == {**BASELINE_GRANTS, **COMPANY_HEAD_GRANTS}
    assert list(policy.readable(actor)) == [task]
    assert list(projects.visible_projects(actor)) == [project]
    assert bonuses.visible(actor).count() == 1
    assert org.visible_departments(actor=actor).count() == 2
    assert users.list_users(actor=actor).filter(pk=anna.user.pk).exists()
    assert AuditEvent.objects.filter(action="role.assigned", metadata__role="company_head").exists()

    # Reading is all. Nothing can be changed, given or removed by it.
    with pytest.raises(PermissionDeniedError):
        tasks.archive_task(actor=actor, task_id=task.pk)
    with pytest.raises(PermissionDeniedError):
        tasks.change_priority(actor=actor, task_id=task.pk, priority="urgent")
    with pytest.raises(PermissionDeniedError):
        projects.rename_project(actor=actor, project_id=project.pk, name="Другое")
    assert not bonuses.can_award(actor)
    with pytest.raises(PermissionDeniedError):
        org.create_department(actor=actor, name="Свой отдел")
    with pytest.raises(PermissionDeniedError):
        users.deactivate_user(actor=actor, user=anna.user)

    client = sign_in(head)
    assert client.get("/api/v1/departments").status_code == 200
    assert client.get("/api/v1/users").status_code == 200
    assert len(client.get("/api/v1/projects").json()["results"]) == 1
    assert client.get("/api/v1/projects").json()["results"][0]["can_manage"] is False


def test_the_role_follows_whoever_stands_at_the_top(
    admin_actor: Actor, make_employee: EmployeeFactory, sales: Department
) -> None:
    from crm.tasks import policy

    first, second = make_employee("first.head"), make_employee("second.head")
    org.set_company_head(actor=admin_actor, user_id=first.user.pk)
    org.set_company_head(actor=admin_actor, title="Директор")  # the caption alone changes nothing
    assert first.user.role_links.filter(role__key="company_head").exists()

    org.set_company_head(actor=admin_actor, user_id=second.user.pk)
    assert not first.user.role_links.filter(role__key="company_head").exists()
    assert second.user.role_links.filter(role__key="company_head").exists()
    assert access.effective_grants(first.user) == BASELINE_GRANTS

    org.set_company_head(actor=admin_actor, user_id=None)
    assert not second.user.role_links.exists()
    assert not policy.readable(Actor.for_user(second.user)).exists()

    # A deleted account leaves the top and loses the role with it.
    org.set_company_head(actor=admin_actor, user_id=first.user.pk)
    users.delete_user(actor=admin_actor, user=first.user)
    assert not first.user.role_links.exists()


# --- More than one account at the top (D067) ----------------------------------


def test_several_accounts_stand_at_the_top(
    admin_actor: Actor, make_employee: EmployeeFactory, manager: Employee
) -> None:
    from crm.access.permissions import COMPANY_HEAD_GRANTS

    first, second, third = (make_employee(name) for name in ("dima", "vanya", "kolya"))
    org.set_company_head(actor=admin_actor, user_id=first.user.pk)
    org.add_company_head(actor=admin_actor, user_id=second.user.pk)
    org.add_company_head(actor=admin_actor, user_id=third.user.pk)

    for one in (first, second, third):
        assert access.effective_grants(one.user) == {**BASELINE_GRANTS, **COMPANY_HEAD_GRANTS}
    found = org.structure(actor=admin_actor)
    assert found.head.user == first.user
    assert found.co_heads == [second.user, third.user]
    assert AuditEvent.objects.filter(action="structure.head_added").count() == 2

    # Nobody stands there twice.
    for again in (first, second):
        with pytest.raises(DomainError) as error:
            org.add_company_head(actor=admin_actor, user_id=again.user.pk)
        assert error.value.code == "already_head"

    # Taken from the top: the role goes with it, the others keep theirs.
    org.remove_company_head(actor=admin_actor, user_id=second.user.pk)
    assert access.effective_grants(second.user) == BASELINE_GRANTS
    assert access.effective_grants(third.user) == {**BASELINE_GRANTS, **COMPANY_HEAD_GRANTS}
    with pytest.raises(DomainError) as error:
        org.remove_company_head(actor=admin_actor, user_id=second.user.pk)
    assert error.value.code == "head_not_found"

    # An additional account made the first one: it is not listed twice, and the
    # previous first one loses the role.
    org.set_company_head(actor=admin_actor, user_id=third.user.pk)
    found = org.structure(actor=admin_actor)
    assert (found.head.user, found.co_heads) == (third.user, [])
    assert access.effective_grants(first.user) == BASELINE_GRANTS
    assert access.effective_grants(third.user) == {**BASELINE_GRANTS, **COMPANY_HEAD_GRANTS}

    # Only whoever manages the organization changes the top.
    for stranger in (Actor.for_user(manager.user), Actor.for_user(first.user)):
        with pytest.raises(PermissionDeniedError):
            org.add_company_head(actor=stranger, user_id=second.user.pk)
        with pytest.raises(PermissionDeniedError):
            org.remove_company_head(actor=stranger, user_id=third.user.pk)


def test_the_first_account_keeps_the_role_while_it_is_also_listed(
    admin_actor: Actor, make_employee: EmployeeFactory
) -> None:
    from crm.access.permissions import COMPANY_HEAD_GRANTS

    first, second = make_employee("dima"), make_employee("vanya")
    org.set_company_head(actor=admin_actor, user_id=first.user.pk)
    org.add_company_head(actor=admin_actor, user_id=second.user.pk)
    # The first place is emptied: the additional account still reads everything.
    org.set_company_head(actor=admin_actor, user_id=None)
    assert access.effective_grants(first.user) == BASELINE_GRANTS
    assert access.effective_grants(second.user) == {**BASELINE_GRANTS, **COMPANY_HEAD_GRANTS}


def test_the_top_over_http(admin_actor: Actor, make_employee: EmployeeFactory) -> None:
    second = make_employee("vanya")
    anna = make_employee("anna")
    org.add_company_head(actor=admin_actor, user_id=second.user.pk)

    reader = sign_in(second)
    body = reader.get("/api/v1/structure").json()
    assert [one["id"] for one in body["head"]["others"]] == [str(second.user.pk)]
    # Standing at the top gives no right to change it.
    refused = reader.post(
        "/api/v1/structure/heads",
        {"user_id": str(anna.user.pk)},
        format="json",
        headers={"Origin": ORIGIN},
    )
    assert refused.status_code == 403
    gone = reader.delete(f"/api/v1/structure/heads/{second.user.pk}", headers={"Origin": ORIGIN})
    assert gone.status_code == 403
