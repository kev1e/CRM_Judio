"use client";

import {
  API_PATHS,
  type Candidate,
  type ParticipantAdded,
  type Project,
  type ProjectInvitation,
  type ProjectList,
} from "@crm/contracts";
import { useTranslations } from "next-intl";
import { type FormEvent, useRef, useState } from "react";

import { Icon } from "@/components/icons";
import { ProjectZones } from "@/components/project-zones";
import { callApi } from "@/lib/api-client";

const ERROR_KEYS = [
  "invalid_project_name",
  "project_name_taken",
  "project_not_found",
  "project_closed",
  "department_not_found",
  "departments_required",
  "own_department_required",
  "department_has_participants",
  "last_department",
  "not_in_department",
  "already_member",
  "already_invited",
  "member_not_found",
  "invitation_not_found",
  "invitation_decided",
  "invalid_zone_name",
  "zone_name_taken",
  "zone_not_found",
  "zone_member_not_found",
  "permission_denied",
  "unavailable",
] as const;
type ErrorKey = (typeof ERROR_KEYS)[number];

function toErrorKey(code: string): ErrorKey {
  return (ERROR_KEYS as readonly string[]).includes(code) ? (code as ErrorKey) : "unavailable";
}

type Option = { id: string; name: string };

const fieldClass =
  "h-10 w-full rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const buttonClass =
  "inline-flex h-9 items-center gap-2 rounded-lg border border-border px-3 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";
const primaryClass =
  "inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";
const cardClass = "rounded-2xl border border-border";
const removeClass =
  "inline-flex size-8 items-center justify-center rounded-lg text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";

export function ProjectsPanel({
  initial,
  departments,
  ownDepartmentIds = null,
  candidates,
}: {
  initial: ProjectList;
  /** Open departments that can be put into a project (D056). */
  departments: Option[];
  /** Departments the viewer manages — one of them goes into a new project; null: no such rule. */
  ownDepartmentIds?: string[] | null;
  /** Employees who can be added or invited; empty for somebody who runs no project. */
  candidates: Candidate[];
}) {
  const t = useTranslations("projects");
  const [projects, setProjects] = useState(initial.results);
  const [inbox, setInbox] = useState(initial.invitations_to_decide);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ErrorKey | null>(null);
  const [notice, setNotice] = useState<"added" | "invited" | null>(null);
  const [renaming, setRenaming] = useState<string | null>(null);
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const createRef = useRef<HTMLFormElement>(null);

  function put(project: Project) {
    setProjects((current) =>
      current.some((item) => item.id === project.id)
        ? current.map((item) => (item.id === project.id ? project : item))
        : [...current, project].sort((a, b) => a.name.localeCompare(b.name, "ru")),
    );
  }

  async function send<T>(
    path: string,
    method: "POST" | "PATCH" | "DELETE",
    body?: unknown,
  ): Promise<T | null> {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await callApi<T>(path, { method, body });
      if (!result.ok) {
        setError(toErrorKey(result.code));
        return null;
      }
      return result.data ?? ({} as T);
    } finally {
      setBusy(false);
    }
  }

  async function change(path: string, method: "POST" | "PATCH" | "DELETE", body?: unknown) {
    const project = await send<Project>(path, method, body);
    if (project) {
      put(project);
    }
    return project !== null;
  }

  async function remove(project: Project) {
    if (!window.confirm(t("confirmDelete", { name: project.name }))) {
      return;
    }
    const done = await send<object>(`${API_PATHS.projects}/${project.id}`, "DELETE");
    if (done) {
      setProjects((current) => current.filter((item) => item.id !== project.id));
      await reload();
    }
  }

  /** After a decision the lists are read again: memberships may have changed. */
  async function reload() {
    const result = await callApi<ProjectList>(API_PATHS.projects, { method: "GET" });
    if (result.ok) {
      setProjects(result.data.results);
      setInbox(result.data.invitations_to_decide);
    }
  }

  async function decide(invitation: ProjectInvitation, action: "approve" | "decline" | "cancel") {
    const done = await send<object>(
      `${API_PATHS.projectInvitations}/${invitation.id}/${action}`,
      "POST",
      action === "decline" ? {} : undefined,
    );
    if (done) {
      await reload();
    }
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void change(API_PATHS.projects, "POST", {
      name: String(data.get("name") ?? ""),
      department_ids: data.getAll("department_ids").map(String),
    }).then((ok) => {
      if (ok) {
        createRef.current?.reset();
      }
    });
  }

  function addMember(event: FormEvent<HTMLFormElement>, project: Project) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const userId = String(data.get("user_id") ?? "");
    const departmentId = String(data.get("department_id") ?? "");
    if (!userId || !departmentId) {
      return;
    }
    void send<ParticipantAdded>(`${API_PATHS.projects}/${project.id}/members`, "POST", {
      user_id: userId,
      department_id: departmentId,
    }).then((added) => {
      if (added) {
        put(added.project);
        setNotice(added.outcome);
        setChosen((current) => ({ ...current, [project.id]: "" }));
        form.reset();
      }
    });
  }

  return (
    <div className="flex flex-col gap-6">
      {error ? (
        <p role="alert" className="rounded-lg border border-danger px-3 py-2 text-sm text-danger">
          {t(`errors.${error}`)}
        </p>
      ) : null}
      {notice ? (
        <p role="status" className="rounded-lg border border-border bg-surface px-3 py-2 text-sm">
          {t(notice)}
        </p>
      ) : null}

      {inbox.length > 0 ? (
        <section
          aria-labelledby="projects-inbox"
          className={`${cardClass} flex flex-col gap-3 bg-surface p-5`}
        >
          <h2 id="projects-inbox" className="text-lg font-semibold">
            {t("inboxTitle")}
          </h2>
          <ul className="flex flex-col gap-3">
            {inbox.map((invitation) => (
              <li key={invitation.id} className="flex flex-wrap items-center gap-3 text-sm">
                <span className="min-w-60 flex-1">
                  {t("inboxItem", {
                    requester: invitation.requested_by.name,
                    name: invitation.user.name,
                    department: invitation.department.name,
                    project: invitation.project.name,
                  })}
                </span>
                <button
                  type="button"
                  disabled={busy}
                  aria-label={t("approveLabel", { name: invitation.user.name })}
                  onClick={() => void decide(invitation, "approve")}
                  className={primaryClass}
                >
                  {t("approve")}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  aria-label={t("declineLabel", { name: invitation.user.name })}
                  onClick={() => void decide(invitation, "decline")}
                  className={buttonClass}
                >
                  {t("decline")}
                </button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {initial.can_create && departments.length > 0 ? (
        <form
          ref={createRef}
          onSubmit={create}
          aria-label={t("addTitle")}
          className={`${cardClass} flex flex-wrap items-end gap-4 p-5`}
        >
          <label className="flex min-w-60 flex-1 flex-col gap-1.5 text-sm font-medium">
            {t("nameLabel")}
            <input
              name="name"
              required
              maxLength={150}
              autoComplete="off"
              placeholder={t("namePlaceholder")}
              className={fieldClass}
            />
          </label>
          <button type="submit" disabled={busy} className={primaryClass}>
            <Icon name="plus" />
            {t("create")}
          </button>
          <fieldset className="flex w-full flex-col gap-2">
            <legend className="mb-1.5 text-sm font-medium">{t("departmentsLabel")}</legend>
            <div className="flex flex-wrap gap-x-5 gap-y-2">
              {departments.map((department) => (
                <label key={department.id} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    name="department_ids"
                    value={department.id}
                    defaultChecked={
                      ownDepartmentIds !== null &&
                      ownDepartmentIds.length === 1 &&
                      ownDepartmentIds[0] === department.id
                    }
                    className="size-4 accent-primary"
                  />
                  {department.name}
                </label>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">
              {t(ownDepartmentIds === null ? "departmentsHint" : "departmentsHintOwn")}
            </p>
          </fieldset>
        </form>
      ) : null}

      {projects.length === 0 ? (
        <p className="text-muted-foreground">{t(initial.can_create ? "empty" : "emptyReadOnly")}</p>
      ) : null}

      {projects.map((project) => {
        const base = `${API_PATHS.projects}/${project.id}`;
        const editable = project.can_manage && project.is_active;
        const taken = new Set([
          ...project.members.map((member) => member.user.id),
          ...project.pending_invitations.map((invitation) => invitation.user.id),
        ]);
        const available = candidates.filter((candidate) => !taken.has(candidate.id));
        const selected = available.find((candidate) => candidate.id === chosen[project.id]);
        return (
          <section
            key={project.id}
            aria-labelledby={`project-${project.id}`}
            className={`${cardClass} flex flex-col gap-5 p-5`}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-4">
                <span className="inline-flex size-11 shrink-0 items-center justify-center rounded-xl border border-border">
                  <Icon name="folder" className="size-5" />
                </span>
                <div className="flex flex-col">
                  <h2 id={`project-${project.id}`} className="text-xl font-semibold">
                    {project.name}
                    {project.is_active ? null : (
                      <span className="ml-2 text-sm font-normal text-muted-foreground">
                        ({t("closed")})
                      </span>
                    )}
                  </h2>
                  <p className="text-sm text-muted-foreground">
                    {t("departmentsOf", {
                      names: project.departments.map((d) => d.name).join(", ") || "—",
                    })}
                  </p>
                </div>
              </div>
              {project.can_manage ? (
                <div className="flex flex-wrap gap-2">
                  {project.is_active ? (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setRenaming(renaming === project.id ? null : project.id)}
                      className={buttonClass}
                    >
                      <Icon name="pencil" />
                      {t("rename")}
                    </button>
                  ) : null}
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void change(base, "PATCH", { is_active: !project.is_active })}
                    className={buttonClass}
                  >
                    <Icon name={project.is_active ? "lock" : "unlock"} />
                    {t(project.is_active ? "close" : "reopen")}
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void remove(project)}
                    className={`${buttonClass} border-danger text-danger`}
                  >
                    <Icon name="trash" />
                    {t("delete")}
                  </button>
                </div>
              ) : null}
            </div>

            {renaming === project.id ? (
              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  const name = String(new FormData(event.currentTarget).get("name") ?? "");
                  void change(base, "PATCH", { name }).then((ok) => {
                    if (ok) {
                      setRenaming(null);
                    }
                  });
                }}
                className="flex flex-wrap items-end gap-3"
              >
                <label className="flex min-w-60 flex-1 flex-col gap-1.5 text-sm font-medium">
                  {t("nameLabel")}
                  <input
                    name="name"
                    required
                    maxLength={150}
                    defaultValue={project.name}
                    autoComplete="off"
                    className={fieldClass}
                  />
                </label>
                <button type="submit" disabled={busy} className={primaryClass}>
                  {t("save")}
                </button>
                <button type="button" onClick={() => setRenaming(null)} className={buttonClass}>
                  {t("cancel")}
                </button>
              </form>
            ) : null}

            {editable ? (
              <div className={`${cardClass} flex flex-col gap-3 p-4`}>
                <h3 className="text-base font-semibold">{t("departmentsTitle")}</h3>
                <ul className="flex flex-wrap gap-2">
                  {project.departments.map((department) => (
                    <li key={department.id} className="chip inline-flex items-center gap-1">
                      {department.name}
                      <button
                        type="button"
                        disabled={busy}
                        aria-label={t("removeDepartment", { name: department.name })}
                        onClick={() =>
                          // The viewer may lose the project with their own department.
                          void send<object>(`${base}/departments/${department.id}`, "DELETE").then(
                            (done) => (done ? reload() : undefined),
                          )
                        }
                        className="inline-flex size-5 items-center justify-center rounded text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-60"
                      >
                        ×
                      </button>
                    </li>
                  ))}
                </ul>
                {departments.some((one) => !project.departments.some((d) => d.id === one.id)) ? (
                  <form
                    className="flex flex-wrap gap-2"
                    onSubmit={(event) => {
                      event.preventDefault();
                      const form = event.currentTarget;
                      const id = String(new FormData(form).get("department_id") ?? "");
                      if (id) {
                        void change(`${base}/departments`, "POST", { department_id: id }).then(
                          (ok) => {
                            if (ok) {
                              form.reset();
                            }
                          },
                        );
                      }
                    }}
                  >
                    <select
                      name="department_id"
                      defaultValue=""
                      aria-label={t("addDepartment")}
                      className={`${fieldClass} max-w-xs`}
                    >
                      <option value="">{t("chooseDepartment")}</option>
                      {departments
                        .filter((one) => !project.departments.some((d) => d.id === one.id))
                        .map((one) => (
                          <option key={one.id} value={one.id}>
                            {one.name}
                          </option>
                        ))}
                    </select>
                    <button type="submit" disabled={busy} className={buttonClass}>
                      {t("addDepartment")}
                    </button>
                  </form>
                ) : null}
                <p className="text-xs text-muted-foreground">{t("departmentsHint")}</p>
              </div>
            ) : null}

            <div className={`${cardClass} flex flex-col gap-3 p-4`}>
              <h3 className="flex items-center gap-2.5 text-base font-semibold">
                <Icon name="people" className="size-5" />
                {t("members")}
              </h3>
              {project.members.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t("nobody")}</p>
              ) : (
                <ul className="flex flex-col text-sm">
                  {project.members.map((member) => (
                    <li
                      key={member.user.id}
                      aria-label={t("memberFrom", {
                        name: member.user.name,
                        department: member.department.name,
                      })}
                      className="flex items-center gap-3 border-t border-border py-1.5 pl-2"
                    >
                      <Icon name="person" className="size-[18px] text-muted-foreground" />
                      <span className="w-40 shrink-0 truncate">{member.user.name}</span>
                      <span className="chip" data-tone="blue">
                        {member.department.name}
                      </span>
                      {member.is_active ? null : (
                        <span className="text-muted-foreground">({t("inactiveMark")})</span>
                      )}
                      <span className="flex-1" />
                      {project.can_manage ? (
                        <button
                          type="button"
                          disabled={busy}
                          aria-label={t("remove", { name: member.user.name })}
                          onClick={() => void change(`${base}/members/${member.user.id}`, "DELETE")}
                          className={removeClass}
                        >
                          <Icon name="close" />
                        </button>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}

              {project.pending_invitations.length > 0 ? (
                <div className="flex flex-col gap-1">
                  <h4 className="text-sm font-medium text-muted-foreground">{t("pending")}</h4>
                  <ul className="flex flex-col text-sm">
                    {project.pending_invitations.map((invitation) => (
                      <li
                        key={invitation.id}
                        aria-label={t("pendingItem", {
                          name: invitation.user.name,
                          department: invitation.department.name,
                        })}
                        className="flex items-center gap-3 border-t border-border py-1.5 pl-2"
                      >
                        <Icon name="person" className="size-[18px] text-muted-foreground" />
                        <span className="w-40 shrink-0 truncate">{invitation.user.name}</span>
                        <span className="chip">{invitation.department.name}</span>
                        <span className="flex-1" />
                        <button
                          type="button"
                          disabled={busy}
                          aria-label={t("cancelInvitation", { name: invitation.user.name })}
                          onClick={() => void decide(invitation, "cancel")}
                          className={removeClass}
                        >
                          <Icon name="close" />
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {editable ? (
                <form
                  onSubmit={(event) => addMember(event, project)}
                  aria-label={t("addMember")}
                  className="flex flex-col gap-2 pt-1"
                >
                  <div className="flex flex-wrap items-center gap-3">
                    <select
                      name="user_id"
                      required
                      aria-label={t("employeeLabel")}
                      value={chosen[project.id] ?? ""}
                      onChange={(event) =>
                        setChosen((current) => ({ ...current, [project.id]: event.target.value }))
                      }
                      className={`${fieldClass} min-w-52 flex-1`}
                    >
                      <option value="">{t("chooseEmployee")}</option>
                      {available.map((candidate) => (
                        <option key={candidate.id} value={candidate.id}>
                          {candidate.name}
                        </option>
                      ))}
                    </select>
                    <select
                      name="department_id"
                      required
                      aria-label={t("fromDepartmentLabel")}
                      disabled={!selected}
                      key={selected?.id ?? "none"}
                      className={`${fieldClass} min-w-48 flex-1`}
                    >
                      {selected ? null : <option value="">{t("fromDepartmentLabel")}</option>}
                      {(selected?.departments ?? []).map((department) => (
                        <option key={department.id} value={department.id}>
                          {department.name}
                        </option>
                      ))}
                    </select>
                    <button type="submit" disabled={busy || !selected} className={primaryClass}>
                      {t("add")}
                    </button>
                  </div>
                  <p className="flex items-start gap-2 text-xs text-muted-foreground">
                    <Icon name="info" className="mt-px size-3.5" />
                    {t("addHint")}
                  </p>
                </form>
              ) : null}
            </div>

            <ProjectZones
              project={project}
              editable={editable}
              busy={busy}
              change={change}
              picture={false}
            />
          </section>
        );
      })}
    </div>
  );
}
