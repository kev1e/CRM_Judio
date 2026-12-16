"""Catalogue of CRM permissions (D032-C1).

A permission is a stable code plus the scopes in which it may be granted. Roles
stored in PostgreSQL refer to these codes; a code that is not listed here cannot
be granted. New permissions are added together with the feature that checks them.
"""

from dataclasses import dataclass
from enum import StrEnum


class Scope(StrEnum):
    """How far a grant reaches. Ordered from narrowest to widest."""

    OWN = "own"
    MANAGED_DEPARTMENTS = "managed_departments"
    COMPANY = "company"

    @property
    def breadth(self) -> int:
        return _BREADTH[self]

    def covers(self, other: Scope) -> bool:
        return self.breadth >= other.breadth


_BREADTH = {Scope.OWN: 1, Scope.MANAGED_DEPARTMENTS: 2, Scope.COMPANY: 3}


@dataclass(frozen=True, slots=True)
class PermissionDef:
    code: str
    description: str
    scopes: frozenset[Scope]
    # Grantable only through a built-in system role, never through a custom role.
    system_role_only: bool = False


_COMPANY_ONLY = frozenset({Scope.COMPANY})
_DEPARTMENT_OR_COMPANY = frozenset({Scope.MANAGED_DEPARTMENTS, Scope.COMPANY})

_ANY_SCOPE = frozenset({Scope.OWN, Scope.MANAGED_DEPARTMENTS, Scope.COMPANY})

# Task permissions. For a task the scopes mean: OWN — tasks assigned to the user;
# MANAGED_DEPARTMENTS — additionally, tasks whose responsible department the user
# manages; COMPANY — every task. A wider scope includes the narrower ones.
_TASK = (
    PermissionDef("task.read", "See tasks.", _ANY_SCOPE),
    PermissionDef(
        "task.create",
        "Create tasks. OWN (every employee, D050): set a task to any colleague or to "
        "oneself, the department follows the assignee. MANAGED_DEPARTMENTS / COMPANY "
        "(D037): additionally choose the department, the priority and the project.",
        _ANY_SCOPE,
    ),
    PermissionDef("task.update", "Edit a task's title and description.", _ANY_SCOPE),
    PermissionDef("task.status", "Move a task between statuses, including completion.", _ANY_SCOPE),
    PermissionDef("task.deadline", "Change a task's deadline.", _ANY_SCOPE),
    PermissionDef("task.checkpoints.use", "Add checkpoints and tick them.", _ANY_SCOPE),
    PermissionDef("task.comment", "Comment on a task and edit one's own comments.", _ANY_SCOPE),
    PermissionDef(
        "task.comment.delete", "Delete anybody's comment on a task (D038).", _DEPARTMENT_OR_COMPANY
    ),
    PermissionDef("task.attach", "Attach files to a task.", _ANY_SCOPE),
    PermissionDef("task.attachment.delete", "Remove a file from a task.", _DEPARTMENT_OR_COMPANY),
    PermissionDef(
        "task.checkpoints.manage", "Rename and remove checkpoints.", _DEPARTMENT_OR_COMPANY
    ),
    PermissionDef("task.priority", "Change a task's priority.", _DEPARTMENT_OR_COMPANY),
    PermissionDef(
        "task.project", "Put a task into a project or take it out.", _DEPARTMENT_OR_COMPANY
    ),
    PermissionDef("task.reassign", "Change a task's assignee.", _DEPARTMENT_OR_COMPANY),
    PermissionDef(
        "task.archive", "Archive unfinished tasks and reopen archived ones.", _DEPARTMENT_OR_COMPANY
    ),
    PermissionDef(
        "task.delete", "Move tasks to the trash and restore them.", _DEPARTMENT_OR_COMPANY
    ),
)

_ALL = (
    PermissionDef(
        "user.create",
        "Create employee accounts (D018: administrators; managers within managed departments).",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "user.read",
        "See the list of employee accounts and their state.",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef("user.update", "Edit employee account details.", _COMPANY_ONLY),
    PermissionDef("user.deactivate", "Deactivate and reactivate accounts.", _COMPANY_ONLY),
    PermissionDef(
        "user.email.verify",
        "Confirm an employee's recovery email (Q28: administrator only).",
        _COMPANY_ONLY,
        system_role_only=True,
    ),
    PermissionDef(
        "user.recovery.manage",
        "Run account recovery and Telegram re-binding (Q12, Q28, REC-01: administrator only).",
        _COMPANY_ONLY,
        system_role_only=True,
    ),
    PermissionDef(
        "bonus.read",
        "See bonuses: one's own, those of the employees of managed departments, or all.",
        _ANY_SCOPE,
    ),
    PermissionDef(
        "bonus.award",
        "Give a bonus to an employee (never to oneself).",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "dayoff.read",
        "See the table of days off — of one's departments and projects, or of everybody — "
        "and mark one's own days.",
        _ANY_SCOPE,
    ),
    PermissionDef(
        "dayoff.manage",
        "Mark days off, and who covers, for the employees of a department (D053).",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "sheet.read",
        "See the «Таблицы» section: the Google spreadsheets listed for those who run the company.",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "sheet.manage",
        "Add tables to the «Таблицы» section and remove the ones one added.",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "sales.read",
        "See «Продажи и долги»: the figures of the company's sales spreadsheet (D062).",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "adsearch.use",
        "Use «Поиск рекламы»: the shared list of Telegram channels and the search in them (D069).",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "structure.read",
        "See the company structure: every open department with its managers and employees.",
        _COMPANY_ONLY,
    ),
    PermissionDef(
        "department.read",
        "See departments, their members and managers.",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "department.members.manage",
        "Add employees to a department and take them out of it (D055).",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "department.manage",
        "Create and close departments, change members, managers and primary departments.",
        _COMPANY_ONLY,
        system_role_only=True,
    ),
    PermissionDef(
        "role.manage",
        "Create roles and change their grants.",
        _COMPANY_ONLY,
        system_role_only=True,
    ),
    PermissionDef(
        "role.assign",
        "Give roles to users and take them away.",
        _COMPANY_ONLY,
        system_role_only=True,
    ),
    PermissionDef(
        "audit.read",
        "Read audit events (Q14: administrator company-wide; managers for managed departments; "
        "a superuser only with this separate grant).",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "workflow.manage",
        "Configure task statuses and the allowed moves between them (D005, Q09).",
        _COMPANY_ONLY,
        system_role_only=True,
    ),
    PermissionDef(
        "template.manage",
        "Create, edit, publish and retire request templates and choose the departments "
        "they are available in (Q21: administrator only).",
        _COMPANY_ONLY,
        system_role_only=True,
    ),
    PermissionDef(
        "project.manage",
        "Create and close projects of a department, add its own employees, invite others (D018).",
        _DEPARTMENT_OR_COMPANY,
    ),
    PermissionDef(
        "project.read",
        "See every project of the company and who takes part in it, without running any.",
        _COMPANY_ONLY,
    ),
    PermissionDef(
        "project.invitation.approve",
        "Decide invitations of a department's employees into other departments' projects "
        "(D018, Q10; a superuser only with this separate grant, Q29).",
        _DEPARTMENT_OR_COMPANY,
    ),
    *_TASK,
)

REGISTRY: dict[str, PermissionDef] = {p.code: p for p in _ALL}

ADMINISTRATOR_ROLE_KEY = "administrator"
DEPARTMENT_MANAGER_ROLE_KEY = "department_manager"

# What managing a department allows, inside the managed departments only. The role
# is built in and is held exactly by the users who manage at least one department.
DEPARTMENT_MANAGER_GRANTS: dict[str, Scope] = dict.fromkeys(
    (
        "audit.read",
        "department.read",
        "department.members.manage",
        "user.create",
        "user.read",
        "project.manage",
        "project.invitation.approve",
        "bonus.read",
        "bonus.award",
        "dayoff.manage",
        "sheet.read",
        "sheet.manage",
        "sales.read",
        "adsearch.use",
        *(p.code for p in _TASK),
    ),
    Scope.MANAGED_DEPARTMENTS,
)

# D042 (owner's decision, 2026-11-27): the administrator may do everything in the
# CRM, company-wide — configuration, every task and every project. It replaces the
# earlier rule "administrator rights are separate from seeing tasks".
ADMINISTRATOR_GRANTS: dict[str, Scope] = {p.code: Scope.COMPANY for p in _ALL}

# What every active employee may do without any role (D002, Q19): work with the
# tasks assigned to them, and set a task to anybody (D050). Choosing the
# department and the priority of a new task stays the manager's (D037).
_BASELINE_TASK_GRANTS: dict[str, Scope] = dict.fromkeys(
    (
        "task.create",
        "task.read",
        "task.update",
        "task.status",
        "task.deadline",
        "task.checkpoints.use",
        "task.comment",
        "task.attach",
    ),
    Scope.OWN,
)
# ...and see who works where: the structure of the whole company, read-only
# (owner's decision D044). It shows names and departments, never a task.
# ...and read the bonuses they were given themselves (D045).
BASELINE_GRANTS: dict[str, Scope] = {
    **_BASELINE_TASK_GRANTS,
    "structure.read": Scope.COMPANY,
    "bonus.read": Scope.OWN,
    # ...and use the table of days off of their departments and projects (D052).
    "dayoff.read": Scope.OWN,
}

# D046: a manager the administrator chose to read the bonuses of every
# department. The role is built in, given and taken on the «Премии» screen, and
# lost when its holder stops managing departments.
BONUS_VIEWER_ROLE_KEY = "bonus_viewer"
BONUS_VIEWER_GRANTS: dict[str, Scope] = {"bonus.read": Scope.COMPANY}

# D048: whoever stands at the top of the company structure reads everything the
# departments have — tasks, employees, departments, projects, bonuses — and
# changes nothing by that. The role is built in and is held exactly by the
# account attached to the top of the tree.
COMPANY_HEAD_ROLE_KEY = "company_head"
COMPANY_HEAD_GRANTS: dict[str, Scope] = dict.fromkeys(
    (
        "task.read",
        "user.read",
        "department.read",
        "project.read",
        "bonus.read",
        # D052: the days off of everybody.
        "dayoff.read",
        # D060: the «Таблицы» section — reading it and adding tables to it.
        "sheet.read",
        "sheet.manage",
        # D062: the sales and debts dashboard.
        "sales.read",
        # D069: the search for advertisements in Telegram channels.
        "adsearch.use",
        # D050: sets a task for any department and to anybody. Still changes
        # nothing in the tasks of others.
        "task.create",
    ),
    Scope.COMPANY,
)

SUPERUSER_ROLE_KEY = "superuser"
# Q29: company-wide READ of tasks and nothing else. Every action on a task needs
# its own explicit grant through another role.
SUPERUSER_GRANTS: dict[str, Scope] = {"task.read": Scope.COMPANY}
