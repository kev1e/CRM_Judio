# Decision log — confirmed product decisions

Status: **APPROVED** unless marked `PROPOSED` / `OPEN`.

| ID | Decision | Status |
|---|---|---|
| D001 | Internal universal CRM for one company; UX inspired by YouGile, minimal buttons/transitions | APPROVED |
| D002 | Departments and roles are separate; admins create departments and configurable permission roles; user can have multiple roles and memberships | APPROVED |
| D003 | Employee only sees tasks as assignee; manager tasks of managed departments; superuser all company tasks; project membership does not bypass task ACL | APPROVED |
| D004 | Departments + projects; personal staff Kanban; home = My Tasks; task opens modal with collapsible extras and separate edit mode | APPROVED |
| D005 | Admin-managed statuses/columns and legal drag-drop; compact card fields title, priority, due, checkpoint progress, project/dept, assignee | APPROVED |
| D006 | Request is type of task, creator selects eligible specific assignee, immediate assignment; comments/files; checkpoint template and manual additions | APPROVED |
| D007 | Only manager/superuser may change assignee; creator, assignee, manager may edit content subject to read/access scope | APPROVED |
| D008 | One responsible department per task; multi-dept employees' task manager visibility determined by task responsible department | APPROVED |
| D009 | Admin creates versioned visual request templates with 8 field types; historical requests keep published version | APPROVED |
| D010 | Telegram bot + Mini App and bot wizard create requests for authorized employees; no CRM Telegram chat sync/viewer or chat attachment to task | APPROVED |
| D011 | Telegram username/password with bot approval; email recovery contact; Telegram user ID verified; loss of Telegram handled through administrator | APPROVED |
| D012 | In-app + Telegram notifications: assignments, due/overdue, comments/mentions, status, checkpoints, project invitations/approvals, scheduled digests | APPROVED |
| D013 | Employee own analytics, manager managed dept, superuser company; 5 KPIs; visual dashboard builder; Excel/CSV; extensible filters | APPROVED |
| D014 | Admin-only automation configuration; reminders, overdue escalation, reassign on deactivation, scheduled digests | APPROVED |
| D015 | All checkpoints completed do NOT change status automatically; supersedes earlier optional checkpoint-triggered status automation | APPROVED |
| D051 | **Whoever set a task reads it** — the task, its comments, files and form — **and is told when it is done; nothing on it can be changed by that.** Replaces the "creator gets no access" part of Q02 | APPROVED (2026-12-02, owner) |
| D069 | **«Поиск рекламы»**: the company's Ads Parser Mini App moves into the CRM as a section for department managers, the head(s) of the company and the administrator; one shared list of channels; Telegram is read by a separate working account | APPROVED (2026-12-16, owner); built in parts |
| D070 | «Поиск рекламы» on a phone: two tabs («Результаты», «Каналы») and a bottom sheet to start a search | Owner chose it from three drawn variants (2026-12-16) |
| D071 | «Поиск рекламы» on a wide screen: two columns — channels on the left, the search and what it found on the right | Owner chose it from three drawn variants (2026-12-16) |
| D072 | «Поиск рекламы»: a language model (an external service) judges every post, to find native integrations too; replaces «no external AI for channel texts» | APPROVED (2026-12-24, owner) |
| D068 | **«Продажи и долги»: the months as a table whose figures are copied** — one month as text, all months as a table for a spreadsheet | APPROVED (2026-12-14, owner); the layout of the copied text PROVISIONAL |
| D067 | **Several accounts may stand at the top of the company**; each holds the `company_head` role | APPROVED (2026-12-14, owner) |
| D066 | **A screen opened in the last 15 seconds is shown again from the browser's memory**; two API processes; the employees list reads departments in bulk | APPROVED (2026-12-11, owner: "варианты 2 и 3, 15 секунд") |
| D065 | **Switching sections does not reload the page**: only the new screen is fetched; the server still reads the session and the data for every screen | APPROVED (2026-12-11, owner asked for fast switching) |
| D064 | **The CRM on a phone**: the sections are a bar at the bottom with «Ещё»; the board is one list whose statuses fold; a task is moved by a button that lists the statuses | APPROVED (2026-12-11, owner, chosen from drawn variants) |
| D063 | **The CRM opens inside Telegram as a Mini App**, beside the site; there the person is signed in by Telegram's signature, without the password and the approval prompt | APPROVED (2026-12-11, owner); details PROVISIONAL |
| D062 | **«Продажи и долги»**: a dashboard of the company's sales spreadsheet (debt by buyer, the month's sales, months against a year before, buyers) for department managers, the head of the company and the administrator; the CRM reads the sheet with a Google service account | APPROVED (2026-12-10, owner); details PROVISIONAL |
| D061 | **The task screens are filtered by assignee**: a list above the board shows the tasks of one person | APPROVED (2026-12-10, owner) |
| D060 | **Section «Таблицы»**: named links to Google spreadsheets for department managers, the head of the company and the administrator; the same people add tables | APPROVED (2026-12-09, owner); details PROVISIONAL |
| D059 | **The board: several tasks are moved to another status at once, and the finished column is filtered by department and project** | APPROVED (2026-12-09, owner) |
| D058 | **A task somebody set to themselves is theirs to arrange**: besides the assignee's rights, its author-and-assignee sets the priority, edits the checklist, removes files, archives and reopens it | APPROVED (2026-12-09, owner); the exact set PROVISIONAL |
| D057 | **A device stays signed in while it is used**: a session ends after 24 hours without a single request, and in any case 30 days after the sign-in. Replaces "12 hours, never prolonged" of Q13 | APPROVED (2026-12-09, owner); the 30-day cap PROVISIONAL |
| D056 | **A project has no main department.** Whoever creates it picks the departments that take part; the managers of every one of them run the project on equal terms and are told in Telegram when their department is put into it. Replaces the owning department of D018 | APPROVED (2026-12-03, owner) |
| D055 | **A manager adds employees to the department they manage and takes them out.** An employee who already works in another department stays there too, and the managers of that department are told in Telegram. Replaces "only the administrator changes who belongs to a department" | APPROVED (2026-12-03, owner) |
| D054 | **Every department manager who takes part in a project runs it**, on equal terms with the managers of the department the project is attached to. Replaces "only the owning department's managers run the project" of D018 | APPROVED (2026-12-03, owner) |
| D053 | **Days off: the manager also changes the rows of their department, and a day off may name who covers** — somebody of the same department or project; naming nobody is fine. Replaces "only one's own row" of D052 | APPROVED (2026-12-03, owner) |
| D052 | **A monthly table of days off**: every employee ticks their own days; it is read by the people of the same departments and projects, managers included; the head of the company and the administrator read everybody | APPROVED (2026-12-03, owner); details PROVISIONAL |
| D050 | **Every employee and manager sets tasks within their own circle** — themselves, the people and managers of their own departments, the head of the company — **and to somebody of another department only through a project they both take part in. Only the head of the company sets tasks to every department.** Refines D037 | APPROVED (2026-12-02, owner; corrected the same day) |
| D049 | **Every employee, the administrator included, changes their own name, login, password and picture in the CRM** | APPROVED (2026-12-02, owner) |
| D048 | **Whoever stands at the top of the company structure reads everything the departments have** — tasks, employees, departments, projects, bonuses — without the administrator role and without changing anything. Replaces "standing at the top grants nothing" | APPROVED (2026-12-02, owner) |
| D047 | **Telegram: "the task is done" goes to the managers and to whoever set the task; every employee gets a morning list of their open tasks, the most important first** | APPROVED (2026-12-02, owner) |
| D046 | **Bonuses have a size and a currency (rouble, dollar, euro), can be deleted, and the administrator chooses which managers read the bonuses of every department** | APPROVED (2026-12-01, owner) |
| D045 | **Bonuses («Премии»)**: a record of who got a bonus, when and what for. Managers (for employees of the departments they manage) and the administrator add them; employees read | APPROVED (2026-12-01, owner) |
| D044 | **Every employee sees the whole company structure** — all open departments, their managers and employees — read-only, on the «Структура» screen only | APPROVED (2026-12-01, owner) |
| D043 | **Projects, departments and employees can be deleted for good; the CRM has one theme, the dark one.** Replaces the "light and dark themes" part of D022 | APPROVED (2026-12-01, owner) |
| D042 | **The administrator has every permission company-wide**: reads and changes every task, runs every project, decides every invitation, on top of configuration. Replaces "administrator rights are separate from task visibility" (part of D003/D032 and the admin rows of Q29) | APPROVED (2026-11-27, owner) |
| D041 | **A completed task stays in its column for a month, then goes to the archive automatically; "return to work" stays.** Replaces the "immediate automatic archive" part of D016 | APPROVED (2026-11-27) |
| D016 | ~~Enter completed status -> immediate automatic archive~~ (**superseded by D041 on 2026-11-27**); manager/superuser authorized manual archive action; distinct soft-delete Trash and restore | APPROVED |
| D017 | Assignee can change deadline; audit and notify manager | APPROVED |
| D018 | Admin and managers of own dept can create staff; own-dept project invites direct; other-dept requires approval by target-dept manager or privileged superuser | APPROVED |
| D019 | Deactivation reassigns open tasks to manager of employee's primary dept; if none active, authorized superuser fallback | APPROVED |
| D020 | Permissions changes effective immediately including existing sessions; audit significant changes tasks, grants, users, templates, settings | APPROVED |
| D021 | Search global+local; filters by status, priority, due, project/dept, assignee, type, author; personal and shared views | APPROVED |
| D022 | Default Russian + expandable internationalization; ~~light and dark themes~~ (**dark only since D043, 2026-12-01**) | APPROVED |
| D023 | Own VPS + Docker; initial <=20 users; dev/staging/prod; automated test-gated CI/CD; Telegram+dashboard monitoring | APPROVED |
| D024 | Max attachment 100 MB, total volume/storage provider undecided; backup retention 30 days and backup frequency selected after RPO/risk review | APPROVED |
| D025 | Accepted stack (**revised 2026-11-19**, see change log): frontend Next.js + React + TypeScript, Tailwind/shadcn; backend Python with Django + Django REST Framework; Django ORM; PostgreSQL; background workers Celery + Redis; Telegram via aiogram + Telegram Mini App; Docker Compose on VPS; GitHub Actions. NestJS, Prisma and BullMQ are no longer part of the stack | APPROVED |
| D026 | Modular monolith rather than microservices for first release, with the backend implemented on Django/DRF (**approved 2026-11-19**). Repository keeps `apps/web`, `apps/api`, `apps/worker` in S0 | APPROVED |
| D027 | Archive on canonical task using `archived_at` (not copied table); status categories `completed` and `cancelled` distinct | APPROVED |
| D028 | Object storage adapter Local/S3 provider to postpone storage provider decision | PROPOSED |
| D029 | Tooling: pnpm for JS/TS dependencies; Turborepo for monorepo orchestration of build and tests; uv for Python dependencies; Vitest + React Testing Library for frontend unit/component tests; pytest + pytest-django for Django backend, business logic and permissions; Playwright for browser E2E. Vitest is not used for Python packages. CI/CD runs the matching test suites automatically | APPROVED (2026-11-19) |
| D030 | Version policy: use the latest stable release of every program and library, pinned exactly in lockfiles. Supersedes the earlier "do not uncritically choose latest" wording | APPROVED (2026-11-19) |
| D031 | Exceptions to D030: **TypeScript 6.0.3** (latest is 7.0.x) and **ESLint 9.39.5** (latest is 10.x), used after their compatibility with every tool in the repository is verified; **7-day quarantine** for newly published dependencies, with documented exceptions for urgent security fixes. Evidence and the exception procedure in `ARCHITECTURE.md` | APPROVED WITH CONDITIONS (2026-11-19) |
| D032 | Django specifics: **A1** own user model from the first identity migration; **B1** the built-in Django admin site is neither installed nor used and `/admin` is not reachable — all administration goes through the CRM's own Next.js interface over the DRF API; **C1** own scoped RBAC (scopes `OWN`, `MANAGED_DEPARTMENTS`, `COMPANY`) on Django ORM + PostgreSQL, Django Groups and model permissions are not a source of truth for CRM business rights. Mandatory requirements in the section "D032" below | APPROVED (2026-11-20) |
| D040 | **Requests by template are submitted by managers** (not by every employee). Refines D006 and Q21 in line with D037 | APPROVED (2026-11-26) |
| D039 | Task attachments are stored in **object storage** (S3-compatible), not on the VPS disk. Supersedes the storage location of Q16; the other parts of Q16 (allowed formats, 100 MB per file, no mandatory antivirus) stand. The provider, its jurisdiction and backup arrangements are OPEN | APPROVED (2026-11-26) |
| D038 | **Comments can be deleted, by the manager** of the task's responsible department. The author alone cannot delete. **No time limit** for editing one's own comment | APPROVED (2026-11-26) |
| D037 | **A manager creates tasks; the assignee may be a manager or an employee** (**since D050, 2026-12-02: every employee also sets plain tasks to anybody; choosing the department stays the manager's**). Replaces the provisional rule "any employee creates a task for any department" | APPROVED (2026-11-26) |
| D036 | A newly provisioned employee **chooses their own password on a one-time CRM page after binding Telegram**. The administrator never knows or sets an employee's password. Details and safeguards below | APPROVED (2026-11-25) |
| D033 | **Python 3.14.10** is the primary version for development, staging and production. **Python 3.15.2** is used only for an additional compatibility run in CI. A move to 3.15 may be proposed after the critical dependencies (Celery, kombu, billiard, redis-py, pytest-django, drf-spectacular) officially declare support | APPROVED (2026-11-19) |
| D034 | Source control: private GitHub repository `kev1e/CRM_Judio`; development is local and synchronised through Git. No secrets or real credentials in the repository | APPROVED (2026-11-19) |
| D035 | S0 plan approved: Django + DRF backend, pnpm, Turborepo, Vitest, Playwright, uv, pytest, pytest-django, Celery + Redis. Functional sprints do not start until S0 is finished and its baseline checks pass | APPROVED (2026-11-19) |

## D032 — Django specifics (APPROVED 2026-11-20: A1 + B1 + C1)

### A1 — own user model
The CRM user is an own Django model (`AUTH_USER_MODEL`), created by the first identity migration. Django's built-in `auth.User` is not used.

### B1 — no Django admin site
Do not install or use the built-in Django administration panel. Every administrative function is implemented in the CRM's own Next.js interface on top of the Django REST Framework API. Mandatory:

1. One server-side system that checks roles, permissions and access to records.
2. Every change of users, rights, tasks, departments and configuration goes through the corresponding business-logic service.
3. Mandatory audit log of administrative actions.
4. Administrators and managers see only the functions they are allowed to use.
5. Protected CLI commands for emergency restoration of administrative access, with mandatory audit. (The emergency procedure itself is REC-02 and its details are OPEN.)
6. The standard `/admin` route must not be available.

### C1 — own scoped RBAC
Own RBAC implemented with Django ORM and PostgreSQL. Django Groups and standard model permissions are not the source of truth for CRM business rights. Mandatory:

1. Several roles and several departments per employee.
2. Access scopes `OWN`, `MANAGED_DEPARTMENTS`, `COMPANY`.
3. An ordinary employee sees only tasks where they are the assignee.
4. A manager sees tasks of managed departments, determined by the task's responsible department.
5. A superuser sees tasks of the whole company.
6. Changing the assignee is available only to a manager or superuser within their authority.
7. All permissions are checked centrally on the backend.
8. Changes of rights take effect immediately, including for active sessions.
9. All changes of roles and permissions are written to the audit log.
10. Automated access-separation tests.

One authorization service is shared by the REST API, Celery tasks and the Telegram integration.

Consequences fixed in code: `django.contrib.auth`, `admin`, `sessions` and `contenttypes` are not in `INSTALLED_APPS` (guarded by a test); sessions, roles and grants are own tables. The alternatives that were considered (built-in `auth.User`, restricted or primary Django admin, Django groups/permissions, hybrids) are recorded in the Git history of this file.

## Reconciliation notes

- D016 resolves apparent conflict of #81 automatic archive and #82 “manager/superuser archives”: system auto-archive on completion, human-triggered archive/unarchive remains permissioned. Q07 now confirms that privileged manual archival also applies before completion.
- D015 supersedes originally selected potential automation “change status from checkpoints”; user later explicitly chose no status change after completing checkpoints.
- D003 + D007: an author may edit only if task remains visible under assignee/manager/superuser scope; creator status alone does not grant read rights. This exposes a user-experience decision in `OPEN_QUESTIONS.md`.
- Primary department has been resolved under Q01; only admin may change it with audit.

## Change control

Document new approved decisions with date, old behavior, new behavior and affected tests. Claude Code must not silently override a row above.

## Q05–Q09 implementation interpretation and safeguards

- Q05: re-opening is an explicit privileged operation, not simply unsetting `archived_at`. Preserve status history and restore to the last valid non-completed status. If that status has been retired, require an explicit mapped valid non-completed status; do not silently choose. Determine if an earlier manual archive with active status is simply unarchived or treated as reopen; model these operations distinctly.
- Q06: manual purge is not an automatic TTL. Restrict purge to administrator and evaluate legal retention / backups before irreversible removal. Re-check record ACL on Trash and on file restore; purge must not silently destroy required audit evidence. Duration of audit retention remains Q14.
- Q07: manual archive before completion leaves task incomplete, preserves status and completion date as-is, and removes it from active board; track archive reason and actor. It must not inflate completed KPIs.
- Q08: `designated` manager/superuser IDs must be unique per effective scope by validated configuration. Transfer open assigned tasks atomically with deactivation and access revocation; concurrent operations must not leave orphan tasks. If target unavailable, block operation and notify admin.
- Q09: disable/remove status only after an explicit mapping, authorized bulk migration, audit and safe rollback plan; status changes follow role and workflow transition policy. Keep prior status IDs/labels in event history.
- Distinguish `archived_at`, `completed_at`, `deleted_at`; archive, completion and Trash are separate axes. `cancelled` must not be counted as completed.

## Approved Q13–Q14 (2026-11-19)

| ID | Decision | Status |
|---|---|---|
| Q13 | Passwords: minimum 12 characters; reject common/known-compromised passwords; no mandatory periodic rotation. Use progressively increasing rate limiting without permanent account lockout. Telegram login approval challenge expires after 3 minutes and is single-use, bound to the exact login attempt. Web session maximum lifetime is 12 hours (**replaced by D057, 2026-12-09**), and privilege revocation takes effect immediately. | **APPROVED** |
| Q14 | Audit access: administrator has company-wide audit visibility; department manager may view events within their managed department scope; superuser may view audit events only if separately granted audit-read permission, within its granted scope. Audit retained indefinitely until deliberate authorized manual cleanup. | **APPROVED** |

### Q13–Q14 interpretation and safeguards

- Password breach checks must avoid transmitting raw passwords to untrusted services; require safe local datasets or an anonymity-preserving lookup with robust fallback handling. Hash credentials securely, never log them.
- Progressive throttling should consider account and source/IP signals, avoid permanent lockout, and resist username enumeration and abuse of another user's account. Specific rate-limit thresholds remain an implementation proposal requiring security review.
- Session lifetime: cap authenticated web sessions at 12 hours from issuance; new authentication is required after expiry. MFA challenge must expire within 180 seconds and be single-use. Existing sessions cannot ignore permission revocation.
- Audit viewing and export require scoped query enforcement; event visibility must not reveal confidential records from other departments. Cross-department events require record-scoped rules or redaction, not unconditional disclosure.
- Audit cleanup is **manual only**, requires an explicitly authorized, logged administrative action and applicable legal/retention review. Do not run automatic TTL deletion. Retention includes archived/soft-deleted entities and relevant security events; redact sensitive values.


## Approved Q15–Q16 (2026-11-19)

| ID | Approved decision | Status |
|---|---|---|
| Q15 | Disaster recovery objectives: **RPO ≤ 1 hour**, **RTO ≤ 4 hours**, backups retained **30 days**. Implementation must be designed and tested to achieve these targets; no claim of compliance without a successful recovery exercise. | **APPROVED** |
| Q16 | Store task attachments on **local persistent storage on own VPS** for initial production. Total attachment volume unknown. Allow only document files (PDF, Word, Excel), images and ZIP archives, subject to explicitly maintained allowlists. Maximum upload **100 MB per file**. Antivirus scanning is **not required** in the initial version; security validation and quarantine/restrictions still required. | **APPROVED** |

**Implementation consequences (not separately approved products or settings):**
- Design backup architecture for RPO ≤ 1h and RTO ≤ 4h, with off-VPS encrypted DB and file backups, coherent recovery of DB records and files, periodic restoration drills, alerts and a recovery runbook. PostgreSQL PITR/base backups + WAL archival are the recommended approach; choose exact schedules and tools based on a tested design.
- Local file storage MUST use a persistent mounted volume (not an ephemeral container filesystem), private file authorization, streaming 100MB uploads, MIME/content checks, filename/path safety, archive bomb guards, size/quota monitoring, and independent offsite backups.
- No mandatory malware scanner was approved. This does not authorize indiscriminate downloading/executing uploaded files or bypassing file validation. Document the residual malware risk and revisit scanning before accepting untrusted uploads.
- Unknown total volume leaves VPS disk size, thresholds, quotas, backup-provider choice, encryption key custody, data jurisdiction and restore-tested performance OPEN. Avoid selecting a cloud primary file storage provider without new approval.

## Approved Q17–Q18 — Analytics definitions (2026-11-19)

| ID | Approved decision | Status |
|---|---|---|
| Q17 | On-time completion must report **two distinct indicators** for completed tasks with a deadline: one against the **original due date**, another against the **current due date in force at completion**. Preserve all deadline revisions and their audit history. | **APPROVED** |
| Q18 | Measure task completion duration starting at **assignment to the executor**, not at task creation. Reopened tasks must retain **separate execution cycles** as well as the **overall task completion duration**; do not erase previous cycles or reset the overall history. | **APPROVED** |

### Implementation guardrails

- Never overwrite the original due-date baseline or rewrite historic completion events when a due date changes. Time comparisons must use timezone-aware instants and the same inclusion policy for both Q17 indicators.
- Keep cancelled tasks outside completed-task KPI numerators. Checkpoint completion does not complete a task. A manually archived unfinished task is not completed.
- Record enough immutable assignment, completion and reopening events to compute cycle and overall duration accurately. The current stored `completed_at` and archive flags are not sufficient to retain all prior cycles.
- **Still open (no implicit approval):** handling a task created with no deadline or a deadline assigned only later; treatment of deadline-less tasks in denominators; whether reopened tasks count once or per completion cycle in KPI charts; start timestamp after reassignment; whether cycle duration includes waiting while a task is reopened; business-hours vs elapsed-time metric. These require explicit agreed definitions before final analytics release.

## Q19 — Field-level task permissions (APPROVED, 2026-11-19)

- **Status**: task assignee, manager of task's responsible department, or explicitly authorized superuser may change status, only if record ACL, action permission, and administrator-configured transition rules all permit it.
- **Priority**: only manager of responsible department or explicitly authorized superuser with corresponding action permission. Being creator/assignee alone never authorizes priority changes.
- **Checkpoints**: assignee may add checkpoints and mark checkpoints complete/incomplete; authorized manager may also modify checkpoints. Permission to add/check does not confer permission to complete the whole task or change assignee.
- **Comments/files**: authorized assignee and manager can add comments and permitted file attachments to accessible task. The author of a comment can edit *their own comment* while retaining immutable edit history. Comment author rights must not bypass task read ACL.
- **Completion**: task assignee or authorized manager may transition into an administrator-configured `completed` status if the transition is allowed. A superuser may do this only with a separately granted status-transition permission. Completing a task must atomically auto-archive it (Q04); completing all checkpoints alone must never change status.
- **Task content**: author/assignee/manager may edit only fields their explicit action permissions allow and only for a task visible under existing record ACL (Q02). In particular, creator does not receive persistent read/edit access from authorship alone.
- **Deadline**: assignee remains allowed to change due date, with old/new history and manager notification; prior Q17 original/current deadline KPIs remain intact.
- **Assignee change**: manager or specifically authorized superuser only, within approved scope; unchanged.
- **UI**: task remains in read mode until separate edit mode is activated. Backend restrictions apply even if a client bypasses UI; do not silently change approved minimal UX.
- **Auditing**: status/priority/checkpoint/content/due date/attachments and comment edits produce appropriately scoped audit/history events. No secret or private attachment content in audit log.

These decisions supersede any earlier ambiguous wording about who may complete tasks or edit task priority. They do not approve any changes to project/department scopes.

## Q20–Q21 — Views and request templates (APPROVED, 2026-11-20)

| ID | Decision | Status |
|---|---|---|
| **Q20** | Employees create **personal saved views**; managers publish **department-shared saved views** only for their managed departments; administrators publish **company-shared saved views**. Any saved view is only a query/filter preset and **never expands the viewer's underlying record ACL**. | **APPROVED** |
| **Q21** | **Only administrators** may create, modify or publish request templates, including new immutable published versions. A published request template is available **only to explicitly designated departments**; users and the Telegram bot must meet the same eligibility checks. | **APPROVED** |

**Implementation requirements:**
- Shared-view publication has a mandatory explicit scope (`personal`, `department`, `company`), publisher and audit trail. A department view can cover only departments the publishing manager currently manages. Administrative `company` publishing permission does *not* grant the administrator additional task-read permissions.
- Saved view sharing may not grant access to task details, aggregates, exports or records the viewer would not otherwise be allowed to access; evaluate ACL at execution time, including after department/role changes. View owners/publishers may modify and withdraw their own views only within continuing authorized scope; exact transfer-of-ownership policy on deactivation remains open.
- Templates have administrator-controlled allowed-department membership; default deny if a department is not listed. Versioned template submissions must be rechecked for the caller's eligibility and the task's responsible department. Published versions remain immutable and historical submissions keep their original version; publication/deprecation is audited. Department managers and ordinary employees cannot create, edit, publish or change template eligibility.
- **Open (not implicitly approved):** whether a user eligible through several departments must explicitly pick one when creating a request; effects of changing allowed departments on existing draft requests and historic submissions; employee usability of template listing if manager views differ. Do not invent approval paths.

## Q22–Q23 — Telegram group privacy and scheduled digests (APPROVED, 2026-11-20)

| ID | Decision | Status |
|---|---|---|
| **Q22** | The bot may operate **only in Telegram groups explicitly approved by an administrator**. Group interactions are limited to invoking a command and receiving a safe link to a **private** bot conversation or authenticated Telegram Mini App form. **Never post sensitive form fields, task details or confidential values in group messages.** | **APPROVED** |
| **Q23** | Employees receive **personal** scheduled digests; managers receive digests limited to departments they currently manage. Use each recipient's **individual configured IANA timezone**. Failed sends receive **bounded automatic retries** and **notification of terminal failure**. **Exact times and frequency are configurable by an administrator and are NOT approved defaults.** | **APPROVED** |

### Mandatory interpretation and implementation
- Store and check Telegram group IDs against an administrator-maintained allowlist on every incoming group operation. Deny all other groups and group-originated sensitive submission, regardless of membership or guessed URLs. Administrator changes to the allowlist must be audited and take effect promptly.
- Safe group response contains no private task info, unredacted template metadata or reusable authentication secrets. Private deep links must use non-sensitive, short-lived, one-use context references when they carry context. Server must authenticate the employee by verified numeric Telegram user ID and CRM account, and re-check template department ACL before offering or submitting any form.
- Group entry does not sync chats/transcripts into CRM or connect a group thread to a task; respect earlier Q11/Q21 decisions.
- Scheduled digests and instant notifications are distinct. All digest queries must run with the recipient's **current** per-record ACL at execution/send time; departmental reporting must never leak another department's data. Use user timezones, handle DST deliberately, and ensure idempotency under queued retries.
- Retry policy has finite maximum attempts/backoff and Telegram rate-limit handling; terminal failure is recorded and reported to authorized operators, without leaking confidential content. Preserve in-CRM visibility of failures where relevant. Specific retry numbers, digest clock times and cadence stay **OPEN** until separately agreed/configured; no invented fixed schedule.

## Q24–Q25 — APPROVED (2026-11-20)

| ID | Decision | Status |
|---|---|---|
| **Q24** | Employees may open a dedicated **Archive** view but see only tasks authorized by the same record-level ACL as elsewhere. Archived tasks are excluded from active boards and ordinary/default search results. Search provides an explicit `include_archived` filter. Completed archived tasks count in historical completed-task KPIs; manually archived **unfinished** tasks never count as completed. Existing permissioned archive/reopen actions Q04–Q07 remain unchanged. | **APPROVED** |
| **Q25** | Initial production **VPS and primary CRM data storage are located in Russia**. CRM employees may connect from **multiple countries**. These are geographical/product requirements only; no legal compliance, international transfer, backup location, Telegram data-flow or regulatory basis has been approved. | **APPROVED** |

### Boundaries and follow-up required
- Q24 does not grant the task's creator automatic visibility. Archived task comments/files and direct URLs retain the same scoped ACL; permission changes and deactivation apply immediately.
- Historical KPI access is ACL-scoped, and unfinished manual archives must not inflate completed-task numerators. Archive and Trash remain separate.
- Q25's Russian VPS choice is **not approval** to send backups, telemetry, attachments, employee personal data or Telegram-derived data to providers in unreviewed jurisdictions.
- Before production, document data categories and subjects, actual VPS provider/data-center and backup location, employee countries, controller/operator responsibilities, data-flow map (including Telegram and administrators), applicable Russian requirements and other jurisdictions' laws where relevant, cross-border transfer basis, retention and deletion/legal-hold obligations, encryption and access controls. Obtain qualified legal/security review; leave compliance explicitly **OPEN**.

## Q26–Q27 — APPROVED (2026-11-20)

| ID | Approved decision | Status |
|---|---|---|
| **Q26** | Initial target load: **up to 20 simultaneously active users** (concurrent active sessions/real use; do not confuse with total registered accounts). Target monthly availability: **99.5%**. Promote each production release **only after successful required automated tests AND explicit manual administrator approval**. | **APPROVED** |
| **Q27** | Initial functional scope includes **tasks, projects, departments, request-as-task workflows, reporting/analytics and only the references needed to link external CRM entities**. Full internal CRM modules for contacts, companies, deals and products are **deferred**. Do not implement or imply their full CRUD/domain behavior in v1. | **APPROVED** |

### Explicit boundaries; no implied approvals
- 99.5% is a **target**, not a demonstrated SLA or an infrastructure guarantee. Exact uptime probe, evaluation windows, planned-maintenance treatment and exclusions require future sign-off. In a 30-day month, 0.5% corresponds to ~3h36m downtime; an RTO limit of 4h does **not** by itself guarantee this monthly availability target.
- Load test scenarios and acceptance thresholds (throughput, API response p95/p99, file concurrency, number of Celery tasks, realtime updates) are still **OPEN**; do not advertise capacity until measured under representative load on the selected VPS.
- Production deployment requires a protected manual approval gate **after** passing all relevant CI/staging checks. An automated job may execute an approved deployment, but must not self-approve it. Approval actor/identity, audit record, artifact digest, migration handling, rollback and smoke checks are required. Do not equate administrator approval of a release with permission to read private task data.
- Only store **opaque, permission-controlled external CRM links/references** needed for the initially approved workflows. Their provider identifiers, URL schemes, import/sync, external access rules and exact record types are **OPEN**. Do not create contacts/companies/deals/products internal modules by assumption.
- This changes no Q01–Q25, Q30 or other approved policies; Q25 legal/compliance gate remains OPEN.

## Q28–Q29 — APPROVED (2026-11-20)

| ID | Decision | Status |
|---|---|---|
| **Q28** | **Only the administrator confirms/verifies employees' recovery email addresses. Account recovery is exclusively manual and administrator-mediated.** Email alone never authorizes password reset, Telegram binding reset, MFA bypass or access to an account. | **APPROVED** |
| **Q29** | A **superuser has company-wide read access to tasks**. Editing, reassignment, project-invitation approval, deletion/restoration, status changes, archiving and other mutations/approvals require **separate explicit action-specific permission grants**, and backend must verify those permissions. Company-wide task read is not an implicit write or administrator privilege. | **APPROVED** |

### Scope and non-approvals
- **Q28:** An administrator must manually verify the address and record verification actor/time and audit evidence according to an approved procedure. An employee cannot self-certify an email. A verified email is a recovery *contact*, not standalone proof of identity. Preserve Q12: identity verification and Telegram re-binding controlled by an administrator; revoke old binding and pending MFA challenges. **Still OPEN:** identity proof/evidence, whether a mailbox challenge is required as part of administrator verification, delivery provider, security of offline/manual recovery requests, privileged administrator break-glass, email change/reverification policy, and timing/retention of evidence. Do not silently add self-service email-password recovery.
- **Q29:** Superuser role = company task **read** scope, not automatically task write, administrative configuration, audit access, invitation approval, hard delete, or user recovery. Separate grants for each requested action (and applicable record scope) are mandatory. Rights changes revoke immediately under existing requirements. Deny by default, audit privileged operations. Existing Q05–Q07 and Q19 action rules still apply: where they mention an *authorized* superuser, it means explicitly granted permission.
- Preserve all prior Q01–Q27 and Q30 requirements, including administrator's independent system-configuration responsibilities and non-automatic permission to read task bodies merely by being admin.

## REC-01 / REC-02 — APPROVED (2026-11-20), clarification of Q12 and Q28

| ID | Decision | Status |
|---|---|---|
| **REC-01** | **Simple manual employee identity verification for recovery.** The authenticated CRM administrator compares the employee’s identity against existing internal HR/personnel records and obtains confirmation from the employee’s manager. This two-part check is enough for standard recovery. Do not require video calls, selfies, scans of identity documents, face recognition, external identity-proofing services or multi-stage paperwork as routine mandatory steps. The administrator manually performs/approves recovery, records the manager confirmation and audit outcome, and revokes the old Telegram binding plus active login challenges before new binding. | **APPROVED** |
| **REC-02** | **Dedicated emergency administrator account** for break-glass access, with a separate protected activation and use procedure. It is not an ordinary always-on replacement for normal admin access. Emergency use must be tightly restricted, individually attributable, audited and followed by review and credential/session revocation or rotation as appropriate. | **APPROVED** |

**Scope and boundaries:** These decisions supplement rather than alter Q11/Q12/Q13/Q14/Q28/Q29 and the rest of CRM v2.4. “Simple” means low friction **without** permitting self-service email resets, an email-only MFA bypass, an employee choosing their own approver, or an unauthenticated Telegram identity claim. The manager confirming identity is the manager already established by internal HR/organization records; manager confirmation by itself does not grant administrator recovery rights. Restore access only through authenticated administrator actions and record changes in audit without storing sensitive proof material.

**OPEN (not implicitly approved):** exact personnel attributes compared; manager-confirmation channel and fallback if the named manager is absent or is the recovery requester; specific emergency administrator account custody, separation of duties, activation factor, allowed duration, access/rotation and review procedures; lockout/abuse controls on recovery actions; admin recovery if credentials/MFA and break-glass account both fail. Decide these before production; do not invent an email-only bypass or a production recovery secret in the repository.

## Change log

### 2026-11-19 — technology stack change (D025, D026, D029, D030)

Decided by the product owner before any implementation code existed.

| Area | Old | New |
|---|---|---|
| Backend framework | NestJS + TypeScript | Python, Django + Django REST Framework |
| ORM / migrations | Prisma | Django ORM / Django migrations |
| Background jobs | BullMQ + Redis | Celery + Redis (Celery beat for schedules) |
| Telegram | Bot API (library not chosen) | aiogram + Telegram Mini App |
| Monorepo | TypeScript-only monorepo | Polyglot monorepo: pnpm + Turborepo (JS/TS and orchestration), uv (Python) |
| Tests | Vitest/Jest (undecided) + Playwright | Vitest + React Testing Library (frontend), pytest + pytest-django (backend), Playwright (E2E) |
| Version policy | Stable, "do not uncritically choose latest" | Latest stable of everything (D030); approved exceptions in D031; Python per D033 |
| Architecture status | D026 modular monolith PROPOSED | D026 APPROVED |

Unchanged: frontend (Next.js + React + TypeScript), PostgreSQL, Redis, Docker Compose on VPS, GitHub Actions, the `apps/web` / `apps/api` / `apps/worker` layout, and **every functional requirement of CRM v1.3** (D001–D024).

Affected tests: none existed. `TEST_PLAN.md` now names the tools per layer; the required scenarios are unchanged.

### 2026-11-19 — S0 approvals (D031, D033, D034, D035; D032 pending)

- D031 moved from PROPOSED to APPROVED WITH CONDITIONS: TypeScript 6.0.3 and ESLint 9.39.5 only after a compatibility check with all tools; 7-day quarantine with documented security exceptions.
- D033: primary Python changed from the proposed 3.15.2 to 3.14.10; 3.15.2 kept as a CI compatibility run.
- D032 stays PENDING; S0 was implemented so that it does not prejudge it.

Affected documents: `CLAUDE.md`, `README.md`, `prompts/00-bootstrap.md`, `ARCHITECTURE.md`, `DATABASE.md`, `ROADMAP.md`, `INFRASTRUCTURE.md`, `ANALYTICS_AUTOMATIONS.md`, `TELEGRAM.md`, `TEST_PLAN.md`, `OPEN_QUESTIONS.md`.

### 2026-11-20 — specification v2.5 merged; D032, REC-01, REC-02 approved

- The owner supplied specification bundle v2.5 (approved Q01–Q30, REC-01, REC-02). It was merged three-way with the repository documents: business decisions come from v2.5; the stack change log, pinned versions, D029–D035 and the S0 status come from the repository.
- D027 moved from PROPOSED to APPROVED (with the separate `cancelled` category, per Q04).
- D032 moved from PENDING to APPROVED: A1, B1, C1 with the mandatory requirements listed above.
- REC-01: simple recovery — administrator compares HR data and obtains the recorded manager's confirmation; only the administrator resets access, with audit. REC-02: a dedicated reserve administrator account for emergencies, not for daily use; the details of its guarded procedure stay OPEN.
- S0 was merged into `main` (fast-forward) at the owner's instruction.
- The owner asked to continue development and to settle the remaining questions after the first version of the CRM. Unapproved items therefore stay OPEN in `OPEN_QUESTIONS.md`; where code needs a value that is not approved, it is a clearly labelled provisional setting, never a silent business rule.

### 2026-11-25 — S1.2b and S1.3 implemented (no new product decision)

- The owner asked to go straight to development with the v2.5 bundle; it is the bundle already merged on 2026-11-20, so work continued with the next roadmap slices instead of repeating the S0 readiness review.
- Built: the aiogram bot process (S1.2b) and sign-in with Telegram approval, sessions and throttling (S1.3). Approved rules implemented as written: Q13 (180-second single-use approval bound to the attempt and to the numeric Telegram ID, 12-hour absolute sessions, progressive throttling without permanent lockout, fail-closed during a Telegram outage), Q30, D020, D032.
- Engineering choices that are **not** product decisions and are listed as provisional in `OPEN_QUESTIONS.md`: throttle thresholds; a password change ends the user's sessions; long polling for the bot until an HTTPS ingress exists; cookie-based sessions with an origin check; the web application relays `/api/v1/*` to the API.
- Still needs the owner: a bot token from @BotFather to try the flow against real Telegram; how a newly provisioned employee gets a password (before S1.4).

### 2026-11-25 — D036 approved; S1.4 implemented

- **D036 (owner, 2026-11-25):** "сотрудник сам задаёт пароль на одноразовой странице после привязки Telegram". Implemented as: the account is created without a password; right after the employee binds Telegram with the one-time code, the bot sends a one-time link to that Telegram account; the page sets the password. The link works once, for a limited time, only while the account has no password, and does not sign anybody in. `/password` in the private chat sends a fresh link. Replacing an existing or forgotten password is **not** possible this way — that remains administrator-mediated recovery (Q28, REC-01).
- The owner supplied a bot token; the bot was started against the real Telegram API from the development environment (see `TEST_PLAN.md` for what was observed).
- The owner allowed Claude to open pull requests without asking.
- Built in S1.4: provisioning, a new binding code, deactivation and reactivation of accounts through the API and the Users screen. Engineering choices listed as provisional in `OPEN_QUESTIONS.md`: 30-minute lifetime of the password link; reactivation restores the account with its roles, password and binding but nothing that was revoked; before tasks exist, deactivation has nothing to hand over (D019/Q08 join the same transaction in S3).
- New setting `TELEGRAM_API_BASE_URL` (default: Telegram's own server) for a self-hosted Bot API server or a relay, in case the production network cannot reach Telegram directly. Whether one is needed on the Russian VPS (Q25) is an infrastructure question to check at deployment.

### 2026-11-26 — D037, D038, D039 approved

The owner's words: "1. Руководитель ставит задачи, исполнителем может как руководитель так и сотрудник. 2. Нужно удаление, разрешено руководителю, ограничения времени правки не надо. 3. В объектном хранилище."

- **D037**, implemented as: `task.create` is no longer held by every employee; the department manager holds it for the managed departments, so a manager creates tasks for a department they manage. The assignee is an active employee of that department or an active manager of it (a manager need not be a member). An ordinary employee cannot create a task, not even for themselves.
  - Interpretation by Claude, to confirm: "for a managed department only" (a manager cannot address a task to another department), and "assignee from the same department". A wider reach is possible through a custom role with a company-wide `task.create`.
  - Consequence to resolve before S5: D006 says a request's creator selects the assignee. If ordinary employees are to submit templated requests, that needs its own rule; D037 as implemented does not let them.
- **D038**, implemented as: new permission `task.comment.delete` held by the department manager for managed departments. A deleted comment is hidden from everybody and kept in the database with who deleted it and when; the audit log records the deletion without the text. Restoring a deleted comment is not built.
- **D039**: recorded; file storage is the next slice. Q16 previously said "local persistent storage on own VPS" — D039 replaces that part. OPEN: which provider (and whether it satisfies Q25 data-residency expectations), bucket encryption and key custody, how backups of the bucket meet Q15 (RPO ≤ 1 h, 30-day retention).

### 2026-11-26 — attachments implemented (D039, Q16)

- Built: files on tasks. Storage is behind one interface with two adapters: S3-compatible object storage (`FILE_STORAGE=s3`, D039) and a local directory for development and tests (`FILE_STORAGE=local`, the default of the local Compose stack). Nothing but the API reads the storage: a download is authorized against the task and then streamed through the API; there are no public or pre-signed addresses.
- Q16 as implemented: extensions pdf, doc, docx, xls, xlsx, png, jpg/jpeg, gif, webp, zip; the content must match the extension; 100 MB per file checked from the declared length, while reading and on the stored size; archives are inspected by their table of contents only and refused when they unpack to too much; documents with macros (docm/xlsm, or a `vbaProject.bin` inside docx/xlsx) are refused. No antivirus scan (Q16).
- New dependencies: `boto3` (runtime) and `moto`, `boto3-stubs` (tests and typing).
- Not a product decision, listed as provisional in `OPEN_QUESTIONS.md`: who removes a file (the manager), the archive limits, legacy `.doc`/`.xls` accepted without macro inspection, downloads not written to the audit log.
- The S3 adapter was exercised against the `moto` emulator only. It has **not** been run against a real provider: none is chosen yet.

### 2026-11-26 — projects and invitations implemented (D004, D018, Q10; no new product decision)

- Built: projects owned by one department, participants, and the invitation of another department's employee with approval. Approved rules implemented as written: a manager adds an employee of a department they manage directly; anybody else is invited and gets nothing until a manager of the department of participation approves, or a superuser with the separate `project.invitation.approve` grant (Q29); the requester names the department of participation among the employee's current departments and everything is checked again at the decision (Q10); membership never shows a task (D003).
- The administrator role holds no project permission (capability matrix: "only with explicit permissions").
- Tasks are not linked to projects yet (the "optional project" field of a task): next slice.
- Provisional choices are in `OPEN_QUESTIONS.md`.

### 2026-11-26 — a task's optional project implemented (PRD "optional project"; no new product decision)

- A task may carry one project. The manager of the task's department chooses it at creation or later (`task.project`, a manager's field like priority) among the open projects they can see. The card shows "project · department".
- The project is a label for grouping. It gives nobody access to the task (D003): covered by a test in which fellow participants of the task's project still cannot open it.

### 2026-11-26 — D040 approved; request templates, the administrator's side (S5, first slice)

- **D040 (owner, 2026-11-26):** "Подает заявки по шаблонам руководители". Implemented as: a template is offered to a manager for the departments they manage that are on the template's list (Q21). An ordinary employee, the administrator and the read-only superuser are offered nothing. This closes the conflict between D006 ("creator selects the assignee") and D037 noted earlier, and the open point of Q21 about a user eligible through several departments: the manager names the department explicitly when submitting.
- Built: templates with a draft and immutable published versions (D009), the eight field types of PRD §5 as a validated schema, checkpoints per version, the list of departments, retiring, the administrator's "Шаблоны заявок" screen. Only `template.manage` (administrator, built-in roles only) manages them (Q21).
- A published version is immutable in the database as well: a trigger refuses UPDATE and DELETE on `request_templates_version`.
- **Not built yet:** submitting a request by a template and showing its values in the task — the next slice.

### 2026-11-26 — requests by a template (S5, second slice)

- A manager submits a request by a template for a department they manage, if the template is available there (D040, Q21). The check order is: the right to create tasks for the department first, then the template — somebody without the right learns nothing about templates.
- One service, `crm.request_templates.submissions.submit`, validates and creates; the website calls it and the Telegram form will (PRD §5: no duplicated business logic). Values are validated by `crm.request_templates.values` against the published version; unknown keys are refused, not ignored.
- The request is an ordinary task of type `request` (D006): assigned at once, with the version's checkpoints, in the starting status. The answers live in `request_templates_submission`, pointing at the immutable version (D009).
- The answers are shown by `GET /tasks/{id}/form`, which goes through the task's read check (D003): the creator who cannot read the task (Q02) cannot read its answers either.
- Nothing typed into a form reaches the audit log: the event `request.submitted` carries the template, the version, the source and counts only.
- Task creation, attachments, the submission row and the audit event are one transaction; files stored before a failure are removed from the storage.
- Provisional choices are listed in `OPEN_QUESTIONS.md` (latest version only, files and their limit, numbers, required "yes / no", no editing of answers).

### 2026-11-26 — Telegram notifications, first slice (S6)

- An outbox (`notifications_notification`): the domain service writes a row per recipient inside its own transaction and the delivery job is queued after the commit. A rolled-back change notifies nobody; Telegram or the queue being down never fails the change (Q23).
- The job carries only the row's ID. At send time the recipient must be active, bound to Telegram and able to read the task by the same check as the CRM (`task.read`); otherwise the row is marked skipped with a reason code. The text is composed at that moment and never stored.
- Delivery is idempotent on the row's status under a row lock. A crash between Telegram accepting the message and the commit can still produce one duplicate — the same accepted risk as for the login prompt.
- `TelegramRetryAfter` (flood limit) is treated as temporary, in the login prompt too.
- Recipients, wording, retry numbers and the single time zone are provisional (`OPEN_QUESTIONS.md`). No new permission: being notified follows from being able to read the task and being its assignee or its department's manager.

### 2026-11-26 — the request dialogue in the bot (S6, second slice)

- `/request` is an adapter: it collects answers and calls `submissions.offers`, `tasks.eligible_assignees`, `values.clean_one` and `submissions.submit` — the services of the website (PRD §5: one validation for both). Each answer is checked at once by `clean_one`; `submit` checks the whole form again.
- The sender is identified on every step from the numeric Telegram ID of the update and must be an active bound account (Q30). The conversation state is never a source of identity or rights.
- Buttons carry a per-dialogue nonce; a button of an earlier dialogue, of another step or with an out-of-range choice does nothing.
- A submission carries an idempotency key generated when the dialogue starts (`request_templates_submission.idempotency_key`, unique): a repeated delivery of "Подать заявку" returns the same request. The state is cleared before submitting.
- State storage: aiogram FSM in Redis with a 30-minute limit (TELEGRAM.md). It holds the answers until submit or cancel; nothing typed is logged.
- A file is downloaded and checked when sent, and downloaded again at submit; only Telegram's `file_id` is kept in between.

### 2026-11-26 — `/task` in the bot (owner's request)

- The owner asked (2026-11-26) to add creating tasks for particular employees through the bot ("Задача через бота"). Built as the `/task` dialogue in a private chat. It changes no rule: D037 stands — only who may create tasks for a department (its manager) gets the dialogue, and `tasks.create_task` decides.
- Somebody who creates no tasks — an employee, an unbound sender — gets the same single refusal.
- The dispatcher now handles the updates of one chat one at a time (`SimpleEventIsolation`), so a double tap cannot create two tasks: the second tap finds the dialogue finished.

### 2026-11-26 — more notifications (S6, fourth slice)

- A notification is about a task or about a project invitation — exactly one (database constraint).
- At send time: a request to decide goes only while the invitation is still pending and the recipient may still decide it (`invitations_to_decide`); a decision goes only to a requester who still runs the project; "you joined" only to somebody who is still a participant.
- A completed task's link opens the archive.

### 2026-11-27 — sub-columns by project inside a status (owner's request)

- The owner asked for the board's status columns to be divided: the department's own tasks apart from the tasks of each project, **without** a switch between "by status" and "by project".
- Built in the web interface only: inside a status, tasks without a project are grouped by department and shown first, then one sub-column per project, by name. Sub-columns appear only when the board holds more than one such group, and a status shows only the groups it has tasks in.
- The grouping is computed from the cards the API already returned for the viewer; no project or department is shown that the viewer has no task in (D003, Q02). Dragging between statuses is unchanged and never changes the project.

### 2026-11-27 — the same sub-columns in every status (owner's correction)

- The owner asked for the division to be present "in all columns, both in My tasks and in All tasks". Now every status shows the same sub-columns — every department and project the board's tasks belong to — including empty ones, on both boards, even when there is a single group. An empty board keeps plain columns. Supersedes "a status shows only the groups it has tasks in" of the previous entry.

### 2026-11-27 — work in progress by project, folded (owner's change)

- The owner changed the request: the division by projects applies **only to tasks in work**; the other statuses are one plain list; projects are shown as **expandable lists**, so that one sees which projects are in work and unfolds a project to see its tasks. Supersedes the two previous entries about sub-columns.
- Built: in every status of the category "active" the column lists the department (tasks without a project) and each project that has tasks in that status, folded, with a count; a click unfolds the tasks. Groups are stacked, so the column keeps its ordinary width.
- A card moved into such a status unfolds its group, so it does not seem to vanish. What is unfolded is kept while the page is open, not between visits.
- Interpretation, to be confirmed by the owner: unfolding a project shows its tasks **in that status** (in work), not its tasks from "Нужно сделать".

### 2026-11-27 — per-status project settings (owner's request)

- The owner asked for a checkbox "divide tasks by project" when creating and editing a status, and for a setting "whether there is a project in the status at all".
- Built as two settings of a status, managed with `workflow.manage` (administrator) and audited (`task_status.display_changed`): `show_project` — whether cards in the column name their project; `group_by_project` — whether the column is the folded list by project. Dividing requires showing (service check and database constraint).
- They replace the fixed rule "statuses of the category *active* are divided". The migration keeps today's picture: existing *active* statuses start divided; everything shows the project. A new status is not divided unless asked.
- Presentation only: no rule of access, workflow or notification depends on them. The task window still shows the task's project to whoever may read the task.
- Interpretation, to be confirmed by the owner: "whether there is a project in the status" is taken as "whether cards in this column show the project". It does not forbid a task with a project from being in the status.
- The settings are not offered for a status of the category *completed*: a completed task leaves the board at once.

### 2026-11-27 — Company structure (owner's request)

The owner asked for "a hierarchy tree: who is a manager, who is that manager's employee, who answers for what; editable, and people get into it automatically".

- Built as the screen «Структура»: open departments, their managers (the designated one first) and, under them, the department's employees. It is **derived from the departments**, not stored separately, so an employee appears in it the moment they are put into a department and moves with every change of members or managers. A second, independent "who reports to whom" table was deliberately not introduced: it would diverge from the departments that define access.
- "Who answers for what" is a new free-text note on the account, `identity_user.responsibility` (up to 300 characters), edited in the tree. It is a description only: no right depends on it. Changing it is `user.update` (administrator) and is audited (`user.responsibility_changed`).
- Changing who is in which department and who manages it stays on the «Отделы» screen (`department.manage`); the tree links there.
- Visibility follows the existing `department.read`: the administrator sees the whole company (and the list of people in no department), a manager sees the managed departments, an ordinary employee does not see the screen. No new permission was invented.
- Interpretations to be confirmed by the owner: see `OPEN_QUESTIONS.md` ("Company structure").

### 2026-12-24 — D072: a language model judges the posts of a search (owner's decision)

The owner asked for native integrations to be found, was told that this needs a language model and that it lifts the rule carried over from the Mini App («no external AI service for channel texts»), and decided: **a model for every post, GPT, as cheap as possible**. A local model was considered and dropped: the server (2 slow cores, 4 GB) cannot run one.

- `crm.adsearch.ai`: the judge is spoken to in the chat-completions format most providers accept, by plain HTTP (`requests`, already a dependency; no new one). The address, the model and the key are settings (`ADSEARCH_AI_BASE_URL`, `ADSEARCH_AI_MODEL`, `ADSEARCH_AI_API_KEY`), so the provider or the model changes without code. No model name is written into the code: the owner sets the one they pay for.
- Ten posts of one channel go in a request, with a strict answer schema: for each post `ad` / `native` / `none`, a confidence, the advertiser, one sentence of reason. Neighbouring posts show what the channel usually writes about.
- What the verdict does: an explicit mark found by the rules (erid, «реклама») stays an advertisement whatever the model says. Otherwise the model decides: `ad` → «Реклама», `native` → «Возможная» with the mark «Нативная (ИИ)» and its own tab, `none` → not stored (as before, the text of a post that is not an advertisement is never kept).
- The model failing never fails a search: such posts are judged by the rules and counted (`ai_failed`); after two refusals in a row a page stops asking. `ADSEARCH_AI_MAX_POSTS_PER_JOB` (20000) caps one search. An edited post is not re-sent to the model, and the rules do not undo what the model decided.
- The screen says whether the model is on, how many posts it judged, and under a found post — the model's reason, confidence and advertiser. A person's verdict stays above the model's.

PROVISIONAL (in `OPEN_QUESTIONS.md`): the mapping of `native` to «Возможная»; the confidence is shown but nothing is filtered by it; whether everybody may start a search that spends money or only some.

Not verified: no request was made to a real model — there is no key in the development environment, and the provider's site is not reachable from it. The request format is written from the widely used chat-completions convention and is tested only against a stand-in. How well a model finds native integrations is unknown until it is tried on the owner's channels.

### 2026-12-16 — D071: «Поиск рекламы» on a wide screen (owner's choice)

The owner asked for everything «in one menu» on the web, was shown three drawn variants (two columns; a side panel; tabs in one card) and chose **two columns**.

- From 64rem: the channels are a column on the left (22rem), the search and the found publications are on the right; the page is wider (`max-w-7xl`). Between 48rem and 64rem the blocks stay one under another, the search first.
- «Добавить каналы» and «Импорт из файла» no longer take the screen all the time: they are two buttons above the list, on every width, and each opens its form.
- The search form is one line on a wide screen (the mode, the limit, the native-ads mark, «Начать поиск» on the right).
- A refusal of the server is shown at the top, across both columns. The phone layout (D070) is unchanged.

Checked in a browser at 1440, 900 and 390 px against an in-memory Telegram.

### 2026-12-16 — D070: «Поиск рекламы» on a phone (owner's choice)

The owner was shown three drawn variants (tabs; a wizard; a feed with sheets) and chose a mix: **the tabs of the first and the sheet of the third**.

- Below 48rem the screen has two tabs: «Результаты · N» (what the search is doing and what it found) and «Каналы · N» (the list, «+ Добавить», «Импорт из файла» — the two forms open by their buttons). A person with no search yet starts on «Каналы».
- A search is started from a round button «＋ Новый поиск», which raises a sheet from the bottom: the modes are eight tiles to tap instead of a drop-down list, then the fields the chosen mode needs, how many channels are marked (with a way to change them), and a full-width «Начать поиск». Starting a search closes the sheet and shows «Результаты». The button is absent while a search is going on.
- The wide screen is unchanged: it is the same components, the phone's parts are hidden by width. No new API, no new data.
- Fixed on the way: the drop-down lists could run out of their card on a narrow screen.

Checked in a browser at 390 px against an in-memory Telegram; not checked inside the real Telegram client.

### 2026-12-16 — D069: «Поиск рекламы» — the Ads Parser Mini App inside the CRM (owner's request)

The owner asked to add "Поиск рекламы в телеграм каналах" to the side menu for managers, the administrator and those who stand at the top of the company, and to rewrite the company's separate Mini App (`kev1e/Judio_Ads_Parser_Bot`: FastAPI, its own SQLite, Telethon worker, React) so that everything works inside the CRM without a second Mini App.

Owner's answers (2026-12-16): the data is **shared** — one list of channels, known days and results for everybody who has the section, one search at a time; Telegram is read by **a separate working Telegram account**, not anybody's personal one.

What the Mini App had and the CRM already gives, so it is **not** carried over: its own sign-in by launch data, its own sessions, CSRF tokens and access list (`ADMIN_TELEGRAM_IDS`) — the CRM's session and the right `adsearch.use` replace them; its bot, Nginx, certificates and backup scripts.

Built in parts, each a reviewable change:

1. **The section, the right, channels and known days** (this entry). `adsearch.use` for `department_manager` (managed departments), `company_head` and the administrator (company). A channel is written as a username, a t.me link or a numeric id; invitation links are refused — the CRM never joins a channel. A channel is in the list once (by username or id). Days cannot be in the future. Until Telegram is connected a channel stays "not looked up yet".
2. The search: the Telegram reader (Telethon, the working account's session on the worker only), the rule-based classifier, the job with real progress, pause, resume and cancel.
3. The results: filters, manual confirmation and rejection, the days without an advertisement.
4. Import of channels and days from XLSX / CSV.

**Part 2 — the search (built 2026-12-16).**

- **Engine.** The Mini App's runner, classifier, date intervals and album grouping are carried over with their tests (`crm.adsearch.scan`, `classifier`, `rules`, `intervals`, `posts`). The classifier is rule-based and local: no ML model on the server, no link is followed (an outside language model was added later by D072). Only posts taken for an advertisement or a possible one are stored; the text of other posts never is.
- **How it runs in the CRM.** A Celery task does the search in pieces of at most ten minutes and queues the next piece, so the queue never holds a task for hours; every page saves its results, counters and position in one transaction. A search dropped by a restart is picked up by a watchdog (every minute) and goes on from the saved place — automatically, unlike the Mini App's "press Continue".
- **One search at a time** for the whole section (a database constraint): the Telegram account is one.
- **Telegram's wait (FloodWait)** is kept in the database (`adsearch_state`) and obeyed in full: a pause, a restart or a new search cannot get around it. No rotation of accounts or proxies.
- **The account.** A separate working Telegram account (owner's answer), through Telethon. Its session is a text secret in the environment (`ADSEARCH_TELEGRAM_SESSION`), produced once in the server's terminal by `manage.py adsearch_login`; the phone, the code and the two-step password are typed there and stored nowhere. The account joins no channel.
- **Private channels are refused** for now (PROVISIONAL) — the list is shared, and who may see a private channel is the owner's decision.
- **Not carried over:** recognising text in pictures and video (it was switched off in the Mini App too); the standalone "look this channel up" queue — a channel is looked up when it is searched.
- **A difference found while porting:** in the current Telethon the address of an inline button sits on `button.type.url`, not `button.url`; the reader takes both. The Mini App's own reader would have missed such buttons.

**Part 3 — what was found (built 2026-12-16).**

- The list shows only publications that still existed when they were last checked; a deleted post is never shown as an advertisement that is out there.
- Tabs «Реклама / Возможная / Все» with counts; search in the text and the channel; a channel filter; sorting by date, score, views or channel; pages. The API also filters by the publication period, a known day, a minimal score, pictures and video.
- **A person's verdict** («Это реклама» / «Не реклама») stands beside the automatic one, which is kept; it can be taken back. It names who decided, changes the numbers of the search and of the known days, and is audited (`adsearch.result_classified`). Anybody who has the section may decide — the list is shared.
- A publication opens with its text **as plain text** and the reasons of the classifier. «Открыть в Telegram» is offered only for a link the CRM itself built (`https://t.me/<channel>/<number>`).
- «Известные даты без найденной рекламы»: the days of the search with nothing found, not read to the end, or failed.
- Not carried over yet: the Mini App's manual review of every post of such a day (it reads Telegram outside a search) — it comes with the last part.

**Part 4 — channels and days from a file (built 2026-12-16).**

- `POST /api/v1/ad-search/import` (multipart): an `.xlsx` or `.csv`/`.tsv` file, or a pasted table in `text`. Without `confirm` the answer only says what was understood (columns, sheets, the first 20 rows, up to 200 rows that cannot be read); with `confirm=true` the channels and their known days are added. **The server keeps no file and no preview**: the browser sends the same file again to confirm (the Mini App kept a stored preview; a stateless import needs no table and no clean-up).
- The reading and its guards are the Mini App's, with its tests: only `.xlsx`/`.csv` (macro and old formats are refused by name and by content), 10 MB, 50 000 rows, 50 columns; the archive is checked before it is opened (entries, unpacked size, compression ratio, `vbaProject.bin`); the workbook is opened read-only and **formulas are never worked out** — a cell with a formula is an unread row; only the channel and the day columns are read, other columns (contacts, prices) are neither kept nor returned.
- Days written `05/06/2026` that read two ways are not guessed: the person chooses day/month or month/day, and nothing is imported before that. A day in the future or before 2013 is left out; its channel is still added.
- A bad row never stops the others. Audited as `adsearch.imported` (counts only). New dependency: `openpyxl` 3.1.5 (released 2024, long past the quarantine).
- Still not carried over: the manual review of every post of a known day.

The real Telegram was **not** exercised: there is no account in the development environment. The search is tested on an in-memory Telegram; the Telethon reader — only as far as it goes without a connection.

PROVISIONAL (in `OPEN_QUESTIONS.md`): private channels; how long results are kept; whether the old Mini App's data is moved.

### 2026-12-14 — D067: several accounts at the top of the company (owner's request)

"Добавить ещё одну роль того, кто стоит как компания, сделай там кнопку «Добавить»." Until now one account could be attached to the top of the structure (D048).

- The first account stays where it was (`CompanyHead`, changed with «Изменить»). Any number of **additional** accounts can be put beside it (`organization_company_co_head`) with the «Добавить» button in the top box; each has «Убрать».
- Every account at the top holds the same built-in `company_head` role: it reads everything the departments have and changes nothing by that. The role is given with the place and taken with it; an account keeps it while it stands there in either way.
- An additional account that is made the first one is no longer listed twice. Nobody stands at the top twice.
- Only whoever manages the organization (the administrator) changes the top; standing there gives no right to change it.
- D050 follows: everybody may set a task to any of the accounts at the top.
- A deleted account leaves the top together with its other places.

API: `head.others` in `GET /structure` and `/structure/head`; `POST /structure/heads {user_id}`; `DELETE /structure/heads/{user_id}`. Audit: `structure.head_added`, `structure.head_removed`.

### 2026-12-14 — D068: copying the figures by month (owner's request)

"Информацию из статистики продаж и долгов можно было копировать помесячно."

- «Продажи и долги» has a table «Цифры по месяцам» for the 12 months shown, newest first: sales, paid, in debt, the number of sales, the same month a year before. It replaces the folded table under the chart. The API gives each month `paid`, `debt` and `count`.
- «Копировать» beside a month puts its figures on the clipboard as a few lines of text; «Копировать все месяцы» copies the table tab-separated, numbers without spaces or a currency sign, so that it pastes into a spreadsheet as numbers. The chosen channel and buyer are applied and named in what is copied.
- Nothing leaves the CRM by itself: copying is the viewer's own action, with the data they already see (`sales.read`).

PROVISIONAL (in `OPEN_QUESTIONS.md`): which lines the copied text has; only the 12 months on the screen can be copied.

### 2026-12-11 — D066: screens kept for 15 seconds; a lighter server path (owner's decision)

After D065 switching was still slow for the owner. Measured on the production server: the network is fine (26 ms), memory and load are fine, but its CPU cores are about four times slower than usual (a simple loop: 0.8 s against 0.2 s), so every screen costs the server 0.2–0.5 s. The owner was offered a faster server plan, code optimisation, and keeping opened screens in memory, and chose the last two, with 15 seconds.

- **Kept for 15 seconds** (`staleTimes.dynamic` of the web app). Returning to a screen opened less than 15 seconds ago shows it from the browser's memory, with no request. **This narrows two earlier rules, by the owner's decision:** such a screen may be up to 15 seconds out of date, and after a session is revoked or an account deactivated the screens already opened stay visible for up to 15 seconds. Every action is still checked by the server, and a screen not in memory is still read anew (D065's "nothing is kept" no longer holds).
- **After the person's own change** (any successful request that is not a read) that memory is dropped and the current screen is read again, so what was just done is never hidden by an older copy.
- **Two API processes** (`--workers 2`): a screen asks the API several things at once, and one Python process answers them one after another. A process is replaced after about 5000 requests.
- **«Сотрудники»**: departments of everybody are read in two queries instead of three per person (64 queries → 6 for 20 people).

Measured here with a throttled browser: a first visit 0.4–0.5 s, a return within 15 seconds 0.12–0.14 s with no request. Not measured on the production server.

### 2026-12-11 — D065: switching sections without a page reload (owner's request)

The owner found switching between sections slow (1–2 seconds on a phone). Every section link used to load the whole page again — the document, the scripts, their start-up. Now the links of the side list and of the phone's bar fetch only the new screen.

- What did **not** change: every screen is still rendered on the server on demand, which asks the API who the session belongs to and reads the data anew. A revoked session or a deactivated account still loses the next screen at once (checked). Nothing is fetched in advance and nothing is kept for later, so no screen is shown stale.
- The pressed tab takes the chosen colour at once and a dot shows that the screen is on its way.
- The start page asks for the session, the statuses and the tasks together instead of one after another.

Measured here with a throttled browser the gain is small (0.47 s → 0.42 s per switch), because locally the server answers in 40–100 ms; on a real phone the reload of the whole page costs more, but that was not measured — the production server is not reachable from the development environment.

### 2026-12-11 — D064: the phone layout (owner's choice)

The owner was shown three ways to move between sections and three ways to show the board on a phone, and chose **the bar at the bottom** and **the board as one list with sections**.

- **Sections.** Below the tablet width the side list is replaced by a bar fixed at the bottom: the first four sections the person has, in the order «Мои задачи», «Все задачи», «Проекты», «Выходные», «Поставленные мной», «Архив», and «Ещё», which opens the rest, the profile and the sign-out. From the tablet width up nothing changes.
- **Board.** On a phone the statuses lie one under another; each folds by the button in its heading. The finished and the cancelled statuses start folded. Folding exists only on a phone — wider, a column is always whole.
- **Moving a task.** Dragging does not work under a finger, so beside each card there is a button that lists the statuses the task may go to (the same rule as dragging, the same request to the server). Not shown on «Поставленные мной» and while several tasks are being chosen.

**Added 2026-12-11, after the owner tried it on a phone** (screens were cut off at the right edge; the outer buttons of the bar sat in the rounded corners):

- The bar keeps away from the screen's edges and bottom, so the outer buttons are not in the rounded corners.
- «Структура» on a phone is an indented list (a department, its manager, the employees under them) instead of the sideways chart.
- «Карта участия» opens at the scale at which the whole figure fits the width (down to 33%).
- «Выходные»: a narrow name column, and each table opens at today.
- «Продажи и долги»: every block fits the width; only the bars of the months scroll sideways inside their block.

No API and no right changed. PROVISIONAL (in `OPEN_QUESTIONS.md`): which four sections are in the bar; which statuses start folded; the folded state is not remembered between visits.

### 2026-12-11 — D063: the CRM as a Telegram Mini App (owner's request)

The owner asked to "move everything into a Telegram Mini App". Answers (2026-12-11): **the site stays** — the CRM opens both in the browser and inside Telegram; inside Telegram the person is **signed in automatically by the Telegram account**; **the whole CRM** is to be available there, built in parts.

This first part is the door:

- **Sign-in.** `POST /api/v1/auth/telegram-app` takes the launch data Telegram gives the page. Its signature (HMAC with the bot's token) and age are checked; the active account bound to that numeric Telegram ID gets a session — the same kind of session as after the browser sign-in (a day without use, 30 days at most, D057). No password and no approval prompt: opening the Mini App from one's own Telegram is what the prompt used to prove. The browser sign-in is unchanged.
- **What it changes for security.** Inside Telegram the account is as safe as the person's Telegram: whoever holds the unlocked Telegram holds the CRM. The password no longer adds a second factor there. This is the owner's decision; it is recorded in `SECURITY.md`.
- **The same session is kept** when the Mini App is opened again by the same person; a session of somebody else on the same phone is never reused.
- **Page `/tg`** reads the launch data from the address fragment, removes it from the address, signs in and goes on to the page asked for (`?to=`, pages of this site only). Telegram's own script is not loaded.
- **Bot.** Over https the button next to the input field opens the CRM, and «Открыть CRM» / «Открыть в CRM» in private chats open inside Telegram; in a group chat and over a local http address they stay plain links. The password-setup link stays a browser link.

PROVISIONAL (in `OPEN_QUESTIONS.md`): launch data is accepted for 10 minutes; Telegram in a browser (web.telegram.org) is not supported, because the CRM forbids being shown in a frame; the bot's button replaces the list of commands. Not yet done: fitting every screen to a phone inside Telegram, Telegram's colours and back button.

### 2026-12-10 — D062: «Продажи и долги» (owner's request)

The owner asked for a dashboard "like Yandex DataLens" over the company's sales spreadsheet: the debt by counterparty and in total (a pie), what was earned in the current month, the months as bars with a comparison to the year before and a filter by channel, sales by a particular counterparty, and — later — expenses and the financial result.

Answers of the owner (2026-12-10): the CRM reads the spreadsheet itself with a **Google service account**; "earned in a month" is **every sale dated in the month, paid or not**; the screen is seen by **the same people as «Таблицы»** (department managers, the head, the administrator); **expenses are postponed** until there is a source for them.

As built:

- **Source.** The spreadsheet stays the source of truth. The worker copies its sales tab every 10 minutes (`sales.sync`) into `sales_sale`, replacing the whole copy; a person may ask for a fresh copy (not more often than once a minute, audited as `sales.refreshed`). A failed reading keeps the previous copy and shows the reason. Nothing is edited in the CRM.
- **What is read.** Only the columns «Канал», «Дата», «Сумма, ₽», «Статус», «Покупатель», found by their headings. A sale is a debt when its status is «ДОЛГ» and paid when «ОПЛАЧЕНО». Lines without a date, an amount or a channel are skipped and counted on the screen.
- **Access to Google.** A service account with the read-only spreadsheets scope; its key is a secret in the environment (`GOOGLE_SERVICE_ACCOUNT_KEY`), the spreadsheet is named by `SALES_SPREADSHEET_ID`. The spreadsheet's address is not in the code. New dependencies: `google-auth`, `requests`.
- **Right.** `sales.read`: `department_manager` (managed departments), `company_head` and the administrator (company). The figures are of the whole company — a manager sees all of them, not a department's share.
- **Screen** `/sales`: two lists (channel, buyer) narrow every block; the month's total with the paid part, the debt part and the same month a year before; the total debt; a ring of the five largest debtors and "the rest"; 12 months of bars beside the same months a year before (also as a table); the 15 largest buyers of the 12 months. Charts are drawn by the CRM itself (SVG), no chart library.

PROVISIONAL (in `OPEN_QUESTIONS.md`): the 10-minute pace; five debtors in the ring and fifteen buyers in the table; a manager sees the whole company's figures; the month is counted by Moscow time (`NOTIFICATION_TIME_ZONE`). Not built: expenses and the financial result.

### 2026-12-10 — D061: the filter by assignee (owner's request)

Above every task screen there is a list «Все исполнители» with the people whose tasks are on that screen; choosing one leaves only that person's tasks in every column (and in the lists of the non-board screens). The list appears only when the screen holds tasks of more than one assignee. It only hides cards on the screen: no new API, no new right, and what the viewer may see is still decided by the server. The choice is not remembered between visits (PROVISIONAL).

### 2026-12-09 — D060: the «Таблицы» section (owner's request)

**Owner, 2026-12-09:** "чтобы в боковом меню у руководителей и у админа и у того кто стоит в компании появилась кнопка таблицы, и внутрь этого раздела добавить таблицу … Таблицы могут добавлять руководители админ и тот кто стоит в компании".

- New app `crm.sheets`, table `sheets_sheet`: a name and a link (`created_by`, `created_at`). The CRM stores no cell of a spreadsheet and never reads it; a table opens in Google in a new tab, and who may open it there is decided by Google.
- Permissions `sheet.read` and `sheet.manage`: `department_manager` (managed departments — any department is enough), `company_head` and the administrator (company). Migration `access.0022_sheets`. An ordinary employee and the read-only superuser do not see the section.
- Everybody who reads the section sees every table in it — tables are not divided by department.
- **Only Google spreadsheets**: the link must be `https://docs.google.com/spreadsheets/d/<id>…` (checked by the service and by a database constraint), so the section cannot be used to link an arbitrary site.
- Whoever added a table removes it; the administrator removes any. Audited: `sheet.added`, `sheet.removed`.
- **The owner's first table is not written into the code or a migration**: the name and the address of a spreadsheet are the company's data and are typed on the screen, like the caption at the top of the structure.

PROVISIONAL (see `OPEN_QUESTIONS.md`): a table opens in a new tab and is not shown inside the CRM; no renaming (remove and add again); managers see all tables, not only those of their department.

### 2026-12-09 — D058, D059: one's own task; several tasks at once; the finished column (owner's requests)

**Owner, 2026-12-09:** "сотрудник не может отредактировать задачу, которую поставил самому себе, сделай так чтобы человек мог"; "чтобы пользователь мог выбрать несколько задач и перенести в другой статус задачи за раз"; "фильтр по отделам и проектам в статусе готово".

**D058.** An assignee could already change the title, the description and the deadline of any task of theirs (baseline `task.update`, `task.deadline`). What was refused on a task set to oneself was everything reserved for the manager. Now `tasks.policy.allowed` gives the person who is both the author and the assignee of a task, without any role: `task.priority`, `task.checkpoints.manage`, `task.attachment.delete`, `task.archive` (archive, and reopen a completed or archived task — the only way to change a finished one, D041). No grant is stored; it follows the two facts and ends when the task is handed to somebody else. A deactivated account gets nothing. Still the manager's on such a task: changing the assignee (D007), the project, the trash.

**D059, several tasks.** On «Мои задачи» and «Все задачи» the button «Выбрать несколько» turns clicks on cards into ticks; the chosen tasks are sent to one status. No new API and no new right: each task goes through the existing transition with every check (allowed move, permission, version). The result says how many moved and how many could not.

**D059, the finished column.** A column whose status is of the "completed" category gets two lists — department and project («Все», each one present in the column, «Без проекта»). It only hides cards on the screen; what the viewer may see is still decided by the server.

PROVISIONAL (see `OPEN_QUESTIONS.md`): which manager's rights a self-set task gives; the filter is not remembered between visits.

### 2026-12-09 — D057: the device is remembered (owner's decision)

**Owner, 2026-12-09:** "чтобы из срмки не выходило каждый раз заново … чтобы запоминало устройство с которого заходишь, если человек не заходил более суток надо зайти заново".

- This replaces the session rule of Q13 ("maximum lifetime 12 hours", never prolonged). The rest of Q13 stands: password rules, rate limiting, the 3-minute single-use Telegram challenge, immediate effect of revocation.
- A session now **slides**: every authenticated request moves `identity_session.expires_at` to "now + 24 hours" (written at most once in 10 minutes). A day without a request ends it; the next visit asks for the login, the password and the confirmation in Telegram again.
- An absolute cap stays: 30 days after the sign-in the session ends however actively it was used (`identity_session_max_lifetime`, migration `identity.0008`).
- The cookie is set for those 30 days; it carries only the random token, and whether the session behind it is alive is decided by the server on every request. Logging out, a password change, deactivation, deletion and Telegram re-binding end sessions at once, as before.
- "Device" means the browser that holds the cookie. Nothing else about the device is stored or compared; another browser or a cleared cookie signs in anew.
- Risk accepted with this decision: a stolen session cookie stays usable for as long as the thief keeps using it, up to 30 days, instead of at most 12 hours. The cookie remains HttpOnly, Secure, SameSite=Lax with the `__Host-` prefix.

PROVISIONAL (see `OPEN_QUESTIONS.md`): the 30-day absolute cap (the owner named only the day of inactivity); no screen listing one's signed-in devices.

### 2026-12-03 — D056: projects without a main department (owner's decision)

**Owner, 2026-12-03:** "Мы можем уйти от ответственного отдела вообще, не нужно указывать какой отдел ответственный, надо сделать так чтобы при создании проекта можно было выбирать отделы, которые участвуют в проекте, как только руководитель выбрал отделы, должна отправляться уведомление о том, что отдел добавлен в проект, уведомление приходит руководителю отдела".

- `projects_project.owning_department` is removed. New table `projects_department` (project, department). Migrations `projects.0003–0005`: every existing project keeps its former owning department and gets every department a participant comes from; then the column is dropped. **Not reversible** (there is no main department to go back to); no project, participant or zone is lost.
- **Creating.** Whoever holds `project.manage` (a department manager, the administrator) names the project and ticks one or more open departments. A manager includes at least one department they manage; the administrator — any.
- **Who runs a project:** the managers of every department of the project, equally (rename, close, delete, participants, zones, departments), plus a department manager who is a participant (D054), plus the administrator. Who sees it: the same people and its participants.
- **Changing departments later:** whoever runs the project adds a department (`project.department_added`) or takes one out (`project.department_removed`) — not while that department's people take part, and never the last one. The department a participant comes from becomes a project department automatically (directly added, or approved by that department's manager).
- **Notification.** New kind `project_department_added` (`notifications_notification.project`, `.department`): the managers of a department put into a project — at creation or later — get a Telegram message naming the project, the department and who did it; the author is not told about their own action. Re-checked when sent.
- Unchanged: an employee of a department the actor does not manage is invited and joins after that department's manager approves (D018, Q10); taking part shows no task (D003). Tasks keep exactly one responsible department — this decision is about projects only.
- Deleting a department (D043) no longer needs an heir for its projects: the department simply leaves them. A project may end up with no department; then only the administrator runs it.
- API: `Project.departments` replaces `department`; `POST /projects` takes `department_ids`; `GET /project-departments`, `POST /projects/{id}/departments`, `DELETE /projects/{id}/departments/{department_id}`; `project_department` is gone from invitations.

PROVISIONAL (see `OPEN_QUESTIONS.md`): the manager of an added department is told, not asked; a manager must include a department of their own; the participant's department joins the project automatically.

### 2026-12-03 — D055: a manager fills the own department (owner's decision)

**Owner, 2026-12-03:** "руководитель не может редактировать свой отдел, сделай так, чтобы он мог сам добавлять сотрудника, если он в другом отделе, то руководителю другого отдела приходило оповещение, что его сотрудника взял дополнительно к себе другой руководитель".

- New permission `department.members.manage`: `department_manager` in the managed departments, the administrator company-wide (migration `access.0021`). It is what `organization.add_member` / `remove_member` now require; everything else about a department — name, closing, deleting, managers, the primary department — stays `department.manage` (administrator).
- A manager picks from every active employee of the company: `GET /department-candidates` returns names only (the same names everybody sees in the structure, D044). The department body carries `can_edit_members`.
- Nothing is asked of the other department: the employee is added at once and **stays** in their departments; the new one is an additional, non-primary membership. Audited as before (`department.member_added` / `member_removed`, with the actor).
- **Notification.** New kind `employee_shared` (`notifications_notification.employee`, `.department`): when an employee who already has a department is put into one more — by a manager or by the administrator — the managers of the employee's other departments get a Telegram message naming the employee, the department and who did it. Re-checked when sent: skipped if the employee is no longer in the new department or the recipient no longer manages a department of theirs. Nobody is told about their own action.
- Consequences that follow from existing rules, not new ones: the new department's manager now sees this employee's tasks **of that department** and may assign them tasks there (D003, D050); tasks of the employee's other departments stay invisible to them.

PROVISIONAL (see `OPEN_QUESTIONS.md`): no consent of the other manager and none of the employee; the employee is not notified; a manager also removes employees from the own department; removing tells nobody.

### 2026-12-03 — D054: all department managers in a project run it (owner's decision)

**Owner, 2026-12-03:** "если в проекте есть два и более руководителей отделов, то они все могли редактировать этот проект. пример: сетка привязана к аналитике, редактировать этот проект может только руководитель аналитики, хотя там есть руководитель отдела долги, сделай так, чтобы оба этих руководителя могли редактировать проект".

- `projects.can_manage`: the actor runs a project if their `project.manage` covers the project's department (as before), **or** they manage at least one open department and are a participant of the project.
- "Runs" is everything the owning manager does: rename, close and reopen, delete, add and remove participants, cancel invitations, edit zones. Audit events are unchanged and name the actor.
- Unchanged: an employee of a department the actor does not manage is still only invited and joins after that department's manager approves (D018, Q10). Taking part in a project still shows no task (D003).
- The right follows both facts: leaving the project or ceasing to manage a department takes it away at once. No new permission and no migration.

PROVISIONAL (see `OPEN_QUESTIONS.md`): a manager must be a participant of the project — managing a department some participant comes from is not enough; deleting the project is included.

### 2026-12-03 — D053: managers change days off; who covers (owner's decision)

**Owner, 2026-12-03:** "редактировать может и руководитель и сам сотрудник который выставляет себе дату, добавь, чтобы можно было отмечать кто кого подменять, но это не необходимая вещь, сотрудника отмечают в отделе или проекте".

- New permission `dayoff.manage`: `department_manager` in the managed departments, the administrator company-wide. It lets its holder tick and untick the days of everybody of those departments. The head of the company still only reads (D048).
- `daysoff_day_off.substitute` (optional): who covers for the employee that day. Whoever may change the day may name or remove the substitute. The substitute must be an active employee who shares an open department or an open project with the employee, and never the employee themselves. On the screen the choice is offered from the table (department or project) where the cell was clicked.
- API: `POST /days-off` takes an optional `employee_id`; `POST /days-off/substitute`. Somebody whose days the actor may not change looks non-existent (404). Audited: `dayoff.marked/unmarked` now carry `employee_id`; `dayoff.substitute_set` / `dayoff.substitute_removed`.
- Naming a substitute gives them nothing: no access to tasks, no notification.

PROVISIONAL (see `OPEN_QUESTIONS.md`): the substitute is not asked and not notified; one substitute per day; a manager of a project's department changes only people of their own departments, not other participants of the project.

### 2026-12-03 — D052: the table of days off (owner's request)

**Owner, 2026-12-03:** "таблицу помесячно, чтобы сотрудники могли выбрать когда они будут ставить выходные, как в экселе с чекбоксами, строки это сотрудники, столбцы это даты месяца … видно всем сотрудникам одного отдела и проекта в том числе руководителям. все могут видеть тот кто сидит в компании".

- New section «Выходные» (`/days-off`), new data `daysoff_day_off` (employee, day; one row per ticked day). One month on the screen, a table per department and per project, a row per person, a column per day.
- New permission `dayoff.read`: baseline `own` for every employee; `company` for the built-in `company_head` role and the administrator.
- **Who sees whom.** An employee: the employees and managers of their departments and the participants of the open projects they take part in. A manager additionally sees the projects run by the departments they manage. Company scope: every open department, every open project and the people who are in neither.
- **Who changes.** Everybody ticks only their own row. Audited as `dayoff.marked` / `dayoff.unmarked`.
- A tick is a note for colleagues. Nothing is approved, counted or limited, and it touches neither tasks nor notifications.

PROVISIONAL (see `OPEN_QUESTIONS.md`): a day that has passed cannot be changed; a day is ticked at most a year ahead; no approval and no limit of days. ~~Nobody changes another person's days~~ — changed the same day by D053.

### 2026-12-02 — D051: the author follows the task they set (owner's decision)

After D050 an employee could set a task to their manager and then lost sight of it. Asked whether the author should see the tasks they set, read-only, and hear when they are done, the owner answered: "yes, do so".

- `crm.tasks.policy`: for **reading** (`task.read`) the author of a task counts, next to the assignee, the managers of its department and company-wide readers. Everything that follows reading follows it too: comments, attachments (download), the request form, the history shown in the task window.
- **Nothing else.** No action on the task comes from authorship: not editing, status, deadline, comments, files, reassigning, archiving or deleting. Each still needs its own permission in a scope that covers the task; the task window shows the author no buttons. A deleted task (in the trash) is not shown to the author.
- A new screen «Поставленные мной» (`GET /tasks?view=set`): open tasks the viewer set to somebody else, as a board that cannot be dragged. Tasks set to oneself stay on «Мои задачи».
- The "task done" notification (D047) now reaches the author; its link opens «Поставленные мной» for an employee and «Все задачи» for somebody with a wider view.
- This replaces the sentence of Q02 "the creator does not receive persistent read access from authorship alone" and the line of CLAUDE.md that forbade it. Unchanged: authorship gives no **edit** access; project membership and belonging to a department give nothing.
- Provisional, to be confirmed: the author cannot comment on the task they set; archived tasks they set appear in their «Архив».

### 2026-12-02 — D050: who sets tasks to whom (owner's decision, corrected the same day)

First the owner asked that "an employee can set tasks to anybody — their manager, the responsible person of a project, the very top, themselves; the very top may choose any department and any assignee", then corrected it: **"a manager and an employee cannot set tasks to employees of other departments; to others tasks are set only through projects. Only the one who stands in the company sets tasks to all departments."** The rule as built:

- `task.create` is a baseline right of every employee in the `own` scope. In that scope a task is created **without naming a department**, to somebody of the author's **own circle**: the author themselves, everybody of the departments the author belongs to or manages (colleagues and those departments' managers), and the account at the top of the company structure.
- **Another department's employee is reached only through a project**: the author names an open project they take part in, the assignee must be a participant of it, and the task belongs to that project. Without such a project the answer is `assignee_not_reachable`. A project the author does not take part in "does not exist" for this.
- The task lands in the assignee's primary department (their manager sees it); in the author's when the assignee has none (the head of the company); with no department on either side it is refused (`department_required`).
- Such a task is an ordinary task of normal priority with an optional deadline. Priority and the "request" type stay with whoever creates tasks for departments (D037, `task.priority`, D040).
- **A department manager**: for a managed department — as before (D037), its people and themselves, with priority and project; outside it — the same circle-or-project way as everybody, **plus the managers of the other departments** (owner, 2026-12-02: "let a manager give a task to the manager of another department"): such a task lands in that manager's primary department. Their employees are still reached only through a project, and naming another department is refused.
- **The head of the company** (`company_head`, D048) gets `task.create` company-wide: any department and any active employee as the assignee. The administrator can do the same, because that role holds every permission (D042).
- ~~Setting a task gives no right to read it~~ — changed the same day by D051: the author follows the task, read-only.
- Web: «Новая задача» for everybody. Without the department right the window has title, assignee, «Через проект» (the author's projects; "without a project — own department and the top"), deadline, description. A manager's department list has the extra entry «Руководителям или через проект». «Заявка по шаблону» and the bot's `/task` stay with managers.
- API: `POST /tasks` without `department_id` (optionally with `project_id`); `GET /task-assignees` without `department_id` lists the circle, with `project_id` — the project's participants; `GET /task-projects?member=true` — the author's projects.

### 2026-12-02 — D049: one's own profile (owner's request)

The owner: "let personal data be changed through the CRM: name, login, password, avatar — even for the administrator."

- Screen «Мой профиль», opened from the name at the top of the menu. `PATCH /auth/me` (name, login), `POST /auth/me/password`, `POST`/`DELETE /auth/me/avatar`. Everything acts on the signed-in account only; there is no permission to grant and nobody changes somebody else's account this way.
- **A new login and a new password ask for the current password again**: an open session alone is not enough. Wrong current passwords are slowed down per account (3 free, then 30 s doubling up to 15 min) and audited. The name and the picture need no password.
- **Password:** the Q13 policy; must differ from the current one; the session it was changed in stays, every other session of the account ends and waiting sign-ins are cancelled. Sign-in still needs the approval in Telegram.
- **Login:** the Q30 format, unique; the old login is free at once. Audited with before and after.
- **Picture:** the browser crops the middle of the chosen file to a 256×256 JPEG (which also drops the camera's metadata) and sends it; the server accepts only a PNG or JPEG by signature, up to 300 KB, stores it in the file storage and serves it to any signed-in employee as exactly that image type (`nosniff`, a sandboxing CSP). `GET /avatars` tells the interface who has a picture; everybody else keeps initials. Shown in the menu, on task cards, in statistics, bonuses and the participation map. Deleting an account removes its picture.
- Provisional, to be confirmed: the picture is visible to every employee; the administrator cannot change another person's name, login or picture here (only the note "answers for"); e-mail is not editable in the profile.
### 2026-12-02 — D048: the head of the company reads every department (owner's decision)

The owner: "give the person who stands in «Компания» access to view the information of all departments; do not give him the administrator role; everything the departments have must be open to him."

- A built-in role `company_head` with `task.read`, `user.read`, `department.read`, `bonus.read` and a new `project.read`, all company-wide. It is held exactly by the account attached to the top of the tree: `set_company_head` takes it from the previous account and gives it to the new one in the same transaction; detaching, deleting the account or replacing it removes it. The account already attached on the server gets it by the migration `organization.0003_company_head_role`.
- What opens: «Все задачи» with the tasks of every department (their comments, files and request forms follow `task.read`), the archive, «Сотрудники», «Отделы», every project and the participation map, «Статистика» of everybody, «Премии» of everybody.
- **Reading only.** Creating, editing, reassigning, completing, deleting, managing departments or accounts, running projects, giving bonuses — none of it comes with the role; the screens show no such buttons, and the services refuse.
- `project.read` (company only): seeing every project without running any. `projects.visible_projects` honours it; `can_manage` does not.
- Replaces the 2026-11-27 note "standing at the top grants nothing".

### 2026-12-02 — D047: "task done" to the manager and the morning list (owner's request)

The owner: "after an employee moves a task to Done, the manager must get a notification that the task is done; and morning notifications about the tasks to do, sorted from the most important to the least."

- **Task done.** Completion is now its own notification (`task_completed`, text "✅ … выполнил(а) задачу …" with the department and the assignee) instead of the general "status changed". Recipients: the managers of the task's department (as before) **and whoever set the task** — so an administrator who gave the task hears about it without managing the department; the assignee, when somebody else completed it. Nobody is told about their own action, and the usual re-check at sending applies: an author who may not read the task (Q02) is skipped.
- **Morning list** (`morning_digest`, the personal digest of Q23). One message per employee and day, to everybody who is active, bound to Telegram and has open tasks. It lists the tasks **assigned to them** that are in a "new" or "in work" status and on the board, grouped by priority — urgent, high, normal, low — and inside a group by the nearest deadline (no deadline last); overdue ones are marked; at most 20 are shown and the rest counted. The text is composed when it is sent, from what the person may read at that moment; nothing to do — nothing is sent.
- **When.** `MORNING_DIGEST_TIME` (default `09:00`) in `NOTIFICATION_TIME_ZONE`, on `MORNING_DIGEST_WEEKDAYS` (default Monday–Friday; empty switches it off). The scheduler asks every 10 minutes and sends within three hours after that time, so a worker that was down at nine still sends; a unique row per person and day keeps it to one message.
- Provisional, to be confirmed: 09:00 and working days only (Q23 leaves the clock values to the administrator — they are environment settings for now, not a screen); one time zone for everybody; managers get no separate list of their department's tasks yet.

### 2026-12-01 — D046: size and currency of a bonus, deleting, managers who read every department (owner's request)

The owner: "make a bonus deletable, add a separate column with the size of the bonus and the currency — dollar, rouble, euro — and make it editable which managers see the bonuses of other departments."

- **Size and currency.** `bonuses_bonus.amount` (two decimals, positive) and `currency` (`RUB`, `USD`, `EUR`); both required for a new bonus. Records made before this have no size and show a dash. Whoever reads a bonus reads its size. The CRM still pays nothing and converts nothing.
- **Deleting** (`DELETE /bonuses/{id}`): whoever may give a bonus to that employee — the manager of the employee's department (never their own bonus) and the administrator. The row is removed; the audit log keeps `bonus.removed` with the employee, date, size and currency.
- **Managers who read every department.** A built-in role `bonus_viewer` (`bonus.read` company-wide). The administrator (`role.assign`) ticks managers on the «Премии» screen (`GET /bonuses/viewers`, `PATCH /bonuses/viewers/{user_id}`); only somebody who manages an open department can be chosen, and the role is taken away automatically when they stop managing. It is reading only: giving and deleting stay within the manager's own departments. Giving and taking it is audited as `role.assigned` / `role.revoked`.
- Unchanged from D045: an employee reads only their own bonuses.

### 2026-12-01 — D045: bonuses (owner's request)

The owner: "a new section Bonuses, where bonuses are given to employees, saying when the bonus was and what for; a button to see and to add; the add button is visible to managers and the administrator, seeing the bonuses — to employees."

- New app `crm.bonuses`, table `bonuses_bonus`: employee, date, reason (up to 500 characters), who recorded it. **No amount** — the owner named only "when" and "what for"; the record pays nothing.
- `bonus.award`: the `department_manager` role in managed departments, the administrator company-wide. A manager gives a bonus to an active employee of a department they manage; an employee outside that reach "does not exist". Nobody gives one to themselves; the date is not in the future. Audit: `bonus.awarded` (without the reason text).
- `bonus.read`: a baseline right of every employee for **their own** bonuses; managers additionally read those of the employees of managed departments; the administrator reads all. The read-only superuser role gets nothing extra.
- `GET /bonuses` (list, `can_award`, candidates), `POST /bonuses`. Screen «Премии» for everybody; the «Добавить премию» button only for somebody who may award.
- Provisional, to be confirmed: an employee sees only their own bonuses (not colleagues'); no amount; a record cannot be edited or removed yet; no Telegram notification about a bonus.

### 2026-12-01 — D044: the structure is visible to every employee (owner's decision)

The owner: "a manager does not see the other departments in the structure; make every employee see all departments and all employees, in the structure only."

- New permission `structure.read`, a **baseline** right (held by every active employee without a role, company-wide). `GET /structure` answers with the top of the tree, every open department with its managers and members, and the active people who are in no open department.
- It shows names, logins, departments and "answers for" notes. It opens **no task**, and nothing else widened: the lists of «Сотрудники» and «Отделы» (`user.read`, `department.read`) and every edit (`department.manage`, `user.update`) are as before, so a non-administrator sees the tree without a single button.
- Deactivated and deleted accounts and closed departments are not in the tree.

### 2026-12-01 — D043: deleting projects, departments and employees; dark theme only (owner's decision)

The owner: "make deletion of projects — they need not be kept, neither in Projects nor on the map. Also deletion of employees and departments. Remove the switch to the light version everywhere, leave only the dark CRM."

- **Project** (`DELETE /projects/{id}`, whoever runs it: `project.manage` over its department, i.e. its managers and the administrator). The row is really removed together with its participants, zones and invitations, so it is on no screen and on no map. **Its tasks stay** and simply have no project any more. The audit log keeps `project.deleted` with the name and the counts.
- **Department** (`DELETE /departments/{id}?transfer_to=…`, `department.manage`, i.e. the administrator). The row is really removed. Every task has exactly one responsible department and every project one owning department, so a department that has tasks or projects (archive and trash included) is deleted only with a named department that takes them over; without one the answer is `department_not_empty`. Its employees stay in the company: they leave this department (if it was their primary one, their oldest remaining department becomes primary; with none left they are "without a department"), stop managing it, and leave the projects they took part in on its behalf. Templates stop being offered in it.
- **Employee** (`DELETE /users/{id}`, `user.deactivate` company-wide, i.e. the administrator; never oneself). The account is deactivated by the existing rules first (D019: open tasks go to the designated manager of the primary department, otherwise the deletion is refused; the last administrator stays), then leaves every department, project and role, loses the Telegram binding, e-mail and password, and gives its login back. It is in no list and cannot be restored. **The row itself is kept, unreachable**, because old tasks, comments and the audit log name their author — CLAUDE.md requires that history to survive; only the display name remains readable there.
- Closing a project/department and deactivating an account remain as the reversible alternatives.
- **Dark only.** The theme switch, the light palette and the `next-themes` dependency are removed; `<html>` always carries `dark`, whatever the operating system prefers.
- Provisional, to be confirmed: who may delete (above); transferred tasks become visible to the managers of the receiving department; a deleted manager's department may be left without a designated manager.

### 2026-12-01 — A menu in the bot (owner's request)

The owner asked for a menu to choose from: a new task, a request by a template, open the CRM.

- `/menu` (and a plain `/start` from somebody with an account) answers "Что хотите сделать?" with buttons «Новая задача», «Заявка по шаблону», «Открыть CRM». The first two start the same dialogues as `/task` and `/request`; the third is a link to `WEB_PUBLIC_URL` (written into the text when Telegram would not accept the address on a button, e.g. `localhost`).
- A button is offered only for what the person may do: «Новая задача» to whoever creates tasks for some department, «Заявка по шаблону» to whoever has a template to submit. The dialogue checks the rights again, so a button forwarded or kept from an old menu gives nothing.
- Asking for the menu leaves an unfinished dialogue.
- On start the bot registers its commands (`/menu`, `/task`, `/request`) with Telegram, so they appear behind the chat's own "Menu" button.
- Somebody without an account gets the binding instructions on `/start` and the usual refusal on `/menu`.

### 2026-12-01 — `/task` in the bot asks for the project (owner's request)

After the priority the bot asks "К какому проекту относится задача?" with a button per project and «Без проекта». The list is `tasks.selectable_projects` — the open projects the sender may put a task into, the same as on the website; `create_task` checks the chosen project again, so a project closed in the meantime is refused. When the sender has no project to choose from, the question is not asked and the dialogue is as before.

### 2026-11-30 — Time counter of a task and statistics of employees (owner's request)

The owner asked for statistics per employee — how many tasks are done and cancelled — and for a time counter on every task: how long it stays "not started" and "in work", shown in the employee's statistics too. Seen by the employee and by the manager of their department; a manager sees all employees of the department.

- New table `tasks_status_period`: a stretch of time a task spent in one status with one assignee. Kept by `crm.tasks.timeline.sync`, called from the one place every task change goes through (and after the bulk move when a status is retired). A change of status or of assignee closes the period and opens the next; archive and trash stop the counter, return starts it again.
- A task shows its counter in its window: time in statuses of the kind *new* ("не начато") and of the kind *active* ("в работе"), whoever held the task.
- Screen «Статистика» (`GET /api/v1/statistics/employees`), a card per person: done, cancelled, not started now, in work now; total and average time of the person's tasks before work and in work. After a reassignment the time is split between the people, and the finished task counts for whoever holds it.
- **Who sees whom.** Everybody — their own card. Whoever may list accounts (`user.read`) — those people as well: a manager the employees of managed departments, the administrator everybody (D042). No new permission.
- **Over which tasks.** Only tasks the viewer may read (`policy.readable`), so a statistic tells no more than the board: a manager sees an employee's work in the departments that manager runs; the employee sees all of their own. Tasks in the trash are not counted; archived completed and cancelled ones are.
- **History before this change is unknown.** Nothing recorded when a task entered its status, so for tasks already on the board the counter starts at the moment of the update; the screen says from which date it counts.
- Provisional, to be confirmed: no choice of period (figures are for all time); "cancelled" is counted for the person holding the task when it was cancelled; time is calendar time, not working hours.

### 2026-11-30 — Participation map (owner's mock-up)

The owner sent a mock-up of a screen "Карта участия" and asked to build it as drawn, in the CRM's own style, with every button present.

- New screen `/participation` («Карта участия» in the navigation): a project picker with search and previous/next, three views of the same data — Euler circles, a board by department, a list — a canvas that is dragged and zoomed (50–200%, reset, full screen), a side panel with participants by department and the overlaps, a menu leading to the project and to the company structure.
- Circles are drawn for **any number of departments**: one, two side by side, three and more evenly on a ring, each overlapping its neighbours and all meeting in the middle. Departments that share the most people are placed next to each other. The number of a neighbouring pair is written between the two circles; every other combination (three and more departments, or two that are not neighbours) is summed in the middle and listed by name in the side panel.
- What an overlap means: the zones of responsibility of the project in which people of those departments stand together (`projects_zone`). No new data and no new API — the screen reads `/projects`, so a viewer sees exactly the projects they could already see; the map is read-only. Zones and participants are still changed in the project's card, which now links to the map instead of drawing its own circles.
- Avatars are initials on a coloured circle: the CRM stores no photographs.
- The chosen project is kept in the address (`?project=…`), so the map can be sent as a link.

### 2026-11-30 — Look of the interface (owner's request)

The owner sent a short video of YouGile and asked for the interface "in a similar style". Presentation only; no behaviour, data or permission changed.

- The scene: boards lie on an evening-sky background drawn with CSS gradients (no image, nothing taken from YouGile). The navigation is dark glass with icons, in both themes.
- The board: columns are tinted panels with a coloured stripe by kind of status (new, active, completed, cancelled); cards are white rounded tiles with a status circle, coloured chips for request / priority / deadline, a progress bar for checkpoints and the assignee's initials.
- A task (and every other dialog) opens as a panel on the right side instead of a window in the middle.
- Settings and lists (employees, departments, structure, projects, statuses, templates) sit on a sheet over the scene.
- ~~Light and dark themes both remain.~~ Dark only since D043 (2026-12-01). Colours are tokens in `apps/web/src/app/globals.css`; a region can swap them (`.on-scene`, `.sidebar`) and a nested one can take the theme's back (`.theme`).
- Icons are a few inline SVG drawings in `components/icons.tsx`; no icon package was added.

### 2026-11-27 — D042: the administrator has access to everything (owner's decision)

The owner, working as the administrator, could not approve an invitation into a project and asked first "let the administrator approve", then: "change the rule — the administrator has all access to everything".

- The built-in `administrator` role now holds **every** permission of the catalogue with the `COMPANY` scope: all `task.*` and both `project.*` codes were added to the configuration rights it had (`access.0013_administrator_full_access`; holders' permission versions are bumped).
- Consequences, all intended: an administrator sees «Все задачи» with the tasks of every department, their comments, files and request forms; may create, edit, reassign, complete, archive and delete any task; creates projects for any department, adds anybody to a project **without the approval of that person's manager**, decides any waiting invitation, edits zones; submits requests by any template.
- This replaces the earlier separation "administrative rights ≠ visibility of tasks" for the administrator role only. Unchanged: an employee sees assigned tasks, a manager — managed departments, the superuser role is read-only (Q29), project membership opens no task (D003), every action is still authorized through `crm.access` and audited under the administrator's name.
- Risk recorded for the owner: an administrator account is now a single key to all data. Whoever gets the role, or steals its session, reads everything. Give the role sparingly; the Telegram confirmation at login matters more than before. The emergency administrator account (REC-02) inherits the same reach — to be reconsidered before production.
- No code path was special-cased: only the role's grants changed.

### 2026-11-27 — Zones of responsibility of a project, drawn as overlapping departments (owner's request)

The owner chose, out of six sketches, the Euler picture "departments and shared zones" and asked for it in every project: "when a project is created it must have this picture at once, with employees placed by their departments".

- Every project shows the picture; nothing has to be created for it. Circles are the departments taking part (the project's own department first); a participant stands in the circle of the department they take part from (`projects_member.participation_department`, Q10) — automatically.
- New data: `projects_zone` (a named area inside a project) and `projects_zone_member` (a participant works in the zone; at most one per zone answers for it). A zone whose people come from several departments is drawn on the overlap. Leaving the project removes the person from its zones (cascade).
- Whoever runs the project (`project.manage` for its department) edits zones; everybody who sees the project sees them. Audited: `project.zone_created/renamed/deleted`, `project.zone_member_set/removed`.
- **Access is not touched**: a zone is a description. Standing in a zone, even answering for it, shows no task (D003; tested).
- Drawing limits: one, two and three departments are true overlapping circles. With four or more, every combination of overlaps cannot be drawn on a plane with circles, so each department gets its own circle and shared zones are listed under them.
- Interpretation, to be confirmed: "add employees according to departments" is taken as *placing* the project's participants into the circles. Nobody is added to a project automatically — that still goes through adding a participant and, for another department, its manager's approval (D018, Q10).

### 2026-11-27 — Company structure: a drawn tree, its top, and editing in place (owner's requests)

- "It must be drawn as a tree": the screen draws top → departments → managers → employees with connecting lines.
- "Put … at the very top, later I want to attach his account": the top of the tree is one stored row, `organization_company_head` — a caption written by the administrator and an optional account. **The caption is data, typed on the screen; it is not written into the code or a migration.** ~~Standing at the top grants nothing~~ (**since D048, 2026-12-02, the attached account reads every department**). Changing it is `department.manage`, audited as `structure.head_changed`.
- "I add an employee and it happens automatically, and I can edit the links": links are still derived from departments, and the administrator now changes them in the tree itself — add an employee to a department, move to another department (added there as the primary one, then removed from the old one), make a manager, make designated, take off managing, remove from the department. These are the existing department operations (`department.manage`, same audit events); no new rule of access. The link to «Отделы» was removed from the tree.
- Not built: drawing a link between two arbitrary people that does not follow from a department. It would be a second source of truth next to the departments that define access.

### 2026-11-27 — D041: a completed task stays on the board for a month (owner's decision)

- **Owner, 2026-11-27:** "сделать так чтобы задача в готово лежала месяц после чего она улетала в архив, но оставить функцию вернуть в работу". This replaces the part of D016 "enter completed status → immediate automatic archive" and the matching line of `CLAUDE.md` and PRD §Q04. The rest of D016 stands: manual archive by a manager, Trash separate.
- Completing sets `completed_at` and keeps the task in its column on both boards. The database constraint "completed ⇒ archived" is removed.
- The worker's scheduler (new `beat` service) runs `tasks.archive_completed` every hour: tasks completed more than `COMPLETED_TASK_ARCHIVE_AFTER_DAYS` (30) days ago are archived, each with an audit event `task.archived` (`completed: true`, `reason: retention`, no human actor). Tasks in the Trash are left alone.
- "Вернуть в работу" works from the column and from the archive alike, with the same right as before (`task.archive`: the department's manager; Q05, Q24). The task returns to the status it had before completion (Q07 unchanged).
- A manager may also send a completed task to the archive at once.
- Analytics are unaffected: completion time is still `completed_at` (Q17, Q18).

PROVISIONAL (see `OPEN_QUESTIONS.md`): "a month" is 30 days; a completed task is read-only until reopened (no edits, comments, files or checkpoint ticks); the assignee cannot reopen their own completed task.
