"use client";

import { API_PATHS, type Options, type TaskCreated } from "@crm/contracts";
import { useTranslations } from "next-intl";
import { type FormEvent, useEffect, useState } from "react";

import { Modal } from "@/components/modal";
import { callApi } from "@/lib/api-client";
import { fromLocalInput } from "@/lib/tasks";

const ERRORS = [
  "invalid_title",
  "assignee_not_eligible",
  "assignee_not_reachable",
  "department_not_found",
  "project_not_found",
  "validation_error",
  "permission_denied",
  "unavailable",
] as const;
type ErrorKey = (typeof ERRORS)[number];

const fieldClass =
  "h-11 w-full rounded-md border border-border bg-background px-3 text-base focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

type Option = Options["results"][number];

/** The entry of the department list that means "no department, anybody". */
const ANYBODY = "anybody";

/**
 * A new task. Whoever creates tasks for departments (a manager, the head of the
 * company, the administrator) chooses the department, the project, the priority
 * and the type. Everybody else sets a plain task to anybody — `toAnybody`: only
 * the title, the assignee, the deadline and the description; the task goes to
 * the assignee's department by itself.
 */
export function NewTaskDialog({
  toAnybody = false,
  offerAnybody = false,
  onClose,
  onCreated,
}: {
  toAnybody?: boolean;
  /** A manager: besides the managed departments, the same "to anybody" way. */
  offerAnybody?: boolean;
  onClose: () => void;
  onCreated: (created: TaskCreated) => void;
}) {
  const t = useTranslations("newTask");
  const tBoard = useTranslations("board");
  const tErrors = useTranslations("task.errors");
  const [departments, setDepartments] = useState<Option[] | null>(null);
  const [departmentId, setDepartmentId] = useState("");
  const [assignees, setAssignees] = useState<Option[]>([]);
  // Kept in state: when the list of people changes, a browser left to itself
  // silently picks the first person in it.
  const [assigneeId, setAssigneeId] = useState("");
  const [projects, setProjects] = useState<Option[]>([]);
  // Projects the author takes part in, and the one chosen as the way to
  // somebody of another department.
  const [ownProjects, setOwnProjects] = useState<Option[]>([]);
  const [viaProject, setViaProject] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ErrorKey | null>(null);
  // No department is named: the task goes to somebody of the author's own
  // circle or, through a project, to a participant of it.
  const anybody = toAnybody || departmentId === ANYBODY;

  useEffect(() => {
    if (toAnybody) {
      return;
    }
    let active = true;
    void callApi<Options>(API_PATHS.taskDepartments, { method: "GET" }).then((result) => {
      if (!active) {
        return;
      }
      const list = result.ok ? result.data.results : [];
      setDepartments(list);
      setDepartmentId(list[0]?.id ?? (offerAnybody ? ANYBODY : ""));
    });
    return () => {
      active = false;
    };
  }, [toAnybody, offerAnybody]);

  useEffect(() => {
    if (toAnybody) {
      return;
    }
    let active = true;
    void callApi<Options>(API_PATHS.taskProjects, { method: "GET" }).then((result) => {
      if (active && result.ok) {
        setProjects(result.data.results);
      }
    });
    return () => {
      active = false;
    };
  }, [toAnybody]);

  useEffect(() => {
    if (!toAnybody && !offerAnybody) {
      return;
    }
    let active = true;
    void callApi<Options>(`${API_PATHS.taskProjects}?member=true`, { method: "GET" }).then(
      (result) => {
        if (active && result.ok) {
          setOwnProjects(result.data.results);
        }
      },
    );
    return () => {
      active = false;
    };
  }, [toAnybody, offerAnybody]);

  useEffect(() => {
    if (!anybody && !departmentId) {
      return;
    }
    let active = true;
    const viaQuery = viaProject ? `?project_id=${viaProject}` : "";
    const query = anybody ? viaQuery : `?department_id=${departmentId}`;
    void callApi<Options>(`${API_PATHS.taskAssignees}${query}`, {
      method: "GET",
    }).then((result) => {
      if (active) {
        const people = result.ok ? result.data.results : [];
        setAssignees(people);
        // Whoever was chosen stays only if they are still offered.
        setAssigneeId((current) => (people.some((one) => one.id === current) ? current : ""));
      }
    });
    return () => {
      active = false;
    };
  }, [departmentId, anybody, viaProject]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    const result = await callApi<TaskCreated>(API_PATHS.tasks, {
      method: "POST",
      body: {
        title: String(data.get("title") ?? ""),
        description: String(data.get("description") ?? ""),
        assignee_id: String(data.get("assignee_id") ?? ""),
        due_at: fromLocalInput(String(data.get("due_at") ?? "")),
        ...(anybody
          ? viaProject
            ? { project_id: viaProject }
            : {}
          : {
              department_id: departmentId,
              priority: String(data.get("priority") ?? "normal"),
              project_id: String(data.get("project_id") ?? "") || null,
              task_type: String(data.get("task_type") ?? "task"),
            }),
      },
    });
    setBusy(false);
    if (result.ok) {
      onCreated(result.data);
    } else {
      setError(
        (ERRORS as readonly string[]).includes(result.code)
          ? (result.code as ErrorKey)
          : "unavailable",
      );
    }
  }

  return (
    <Modal labelledBy="new-task-title" onClose={onClose}>
      <h2 id="new-task-title" className="text-xl font-semibold">
        {t("title")}
      </h2>
      {!toAnybody && !offerAnybody && departments !== null && departments.length === 0 ? (
        <>
          <p className="text-muted-foreground">{t("noDepartments")}</p>
          <button
            type="button"
            onClick={onClose}
            className="h-11 w-fit rounded-md border border-border px-4 hover:bg-muted"
          >
            {t("cancel")}
          </button>
        </>
      ) : (
        <form onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
          {error ? (
            <p
              role="alert"
              className="rounded-md border border-danger px-3 py-2 text-sm text-danger"
            >
              {tErrors(error)}
            </p>
          ) : null}
          <label className="flex flex-col gap-1 text-sm font-medium">
            {t("titleLabel")}
            <input name="title" required maxLength={200} autoFocus className={fieldClass} />
          </label>
          {anybody ? <p className="text-sm text-muted-foreground">{t("anybodyHint")}</p> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            {toAnybody ? null : (
              <label className="flex flex-col gap-1 text-sm font-medium">
                {t("departmentLabel")}
                <select
                  value={departmentId}
                  onChange={(event) => {
                    setAssignees([]);
                    setDepartmentId(event.target.value);
                  }}
                  required
                  className={fieldClass}
                >
                  {(departments ?? []).map((department) => (
                    <option key={department.id} value={department.id}>
                      {department.name}
                    </option>
                  ))}
                  {offerAnybody ? <option value={ANYBODY}>{t("anybodyOption")}</option> : null}
                </select>
              </label>
            )}
            <label className="flex flex-col gap-1 text-sm font-medium">
              {t("assigneeLabel")}
              <select
                name="assignee_id"
                required
                value={assigneeId}
                onChange={(event) => setAssigneeId(event.target.value)}
                className={fieldClass}
              >
                <option value="" disabled>
                  {assignees.length === 0 && !anybody ? t("noAssignees") : t("chooseAssignee")}
                </option>
                {assignees.map((person) => (
                  <option key={person.id} value={person.id}>
                    {person.name}
                  </option>
                ))}
              </select>
            </label>
            {anybody && ownProjects.length > 0 ? (
              <label className="flex flex-col gap-1 text-sm font-medium">
                {t("viaProjectLabel")}
                <select
                  value={viaProject}
                  onChange={(event) => {
                    setAssignees([]);
                    setViaProject(event.target.value);
                  }}
                  className={fieldClass}
                >
                  <option value="">{t("viaNoProject")}</option>
                  {ownProjects.map((project) => (
                    <option key={project.id} value={project.id}>
                      {project.name}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            {anybody ? null : (
              <label className="flex flex-col gap-1 text-sm font-medium">
                {t("projectLabel")}
                <select
                  name="project_id"
                  defaultValue=""
                  aria-describedby={projects.length === 0 ? "new-task-no-projects" : undefined}
                  className={fieldClass}
                >
                  <option value="">{t("noProject")}</option>
                  {projects.map((project) => (
                    <option key={project.id} value={project.id}>
                      {project.name}
                    </option>
                  ))}
                </select>
                {/* Always there, so that an empty list explains itself. */}
                {projects.length === 0 ? (
                  <span
                    id="new-task-no-projects"
                    className="text-xs font-normal text-muted-foreground"
                  >
                    {t("noProjectsHint")}
                  </span>
                ) : null}
              </label>
            )}
            {anybody ? null : (
              <label className="flex flex-col gap-1 text-sm font-medium">
                {t("priorityLabel")}
                <select name="priority" defaultValue="normal" className={fieldClass}>
                  {(["low", "normal", "high", "urgent"] as const).map((priority) => (
                    <option key={priority} value={priority}>
                      {tBoard(`priority.${priority}`)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label className="flex flex-col gap-1 text-sm font-medium">
              {t("dueLabel")}
              <input name="due_at" type="datetime-local" className={fieldClass} />
            </label>
            {anybody ? null : (
              <label className="flex flex-col gap-1 text-sm font-medium">
                {t("typeLabel")}
                <select name="task_type" defaultValue="task" className={fieldClass}>
                  <option value="task">{t("typeTask")}</option>
                  <option value="request">{t("typeRequest")}</option>
                </select>
              </label>
            )}
          </div>
          <label className="flex flex-col gap-1 text-sm font-medium">
            {t("descriptionLabel")}
            <textarea
              name="description"
              rows={4}
              maxLength={20000}
              className={`${fieldClass} h-auto py-2`}
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <button
              type="submit"
              disabled={busy}
              className="h-11 rounded-md bg-primary px-4 font-medium text-primary-foreground hover:opacity-90 disabled:opacity-60"
            >
              {busy ? t("creating") : t("create")}
            </button>
            <button
              type="button"
              onClick={onClose}
              className="h-11 rounded-md border border-border px-4 hover:bg-muted"
            >
              {t("cancel")}
            </button>
          </div>
        </form>
      )}
    </Modal>
  );
}
