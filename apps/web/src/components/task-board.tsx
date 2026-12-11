"use client";

import {
  API_PATHS,
  type Status,
  type TaskCard,
  type TaskCreated,
  type TaskList,
} from "@crm/contracts";
import {
  DndContext,
  type DragEndEvent,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { useTranslations } from "next-intl";
import { type ReactNode, useEffect, useState } from "react";

import { NewRequestDialog } from "@/components/new-request-dialog";
import { Icon } from "@/components/icons";
import { NewTaskDialog } from "@/components/new-task-dialog";
import { TaskCardView } from "@/components/task-card";
import { TaskModal } from "@/components/task-modal";
import { callApi } from "@/lib/api-client";
import { type BoardView, canMove, groupCards, groupKey, moveCard } from "@/lib/tasks";

const BOARD_ERRORS = [
  "permission_denied",
  "transition_not_allowed",
  "task_changed",
  "task_not_found",
  "task_archived",
  "task_completed",
  "task_deleted",
  "unavailable",
] as const;
type BoardError = (typeof BOARD_ERRORS)[number];

type Notice =
  | { kind: "completed" }
  | { kind: "createdForOther"; title: string }
  | { kind: "moved"; done: number; failed: number };

const ANY = "";
const NO_PROJECT = "-";
const smallField =
  "h-8 w-full rounded-md border border-border bg-background px-2 text-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

function uniqueNamed(items: { id: string; name: string }[]): { id: string; name: string }[] {
  const byId = new Map(items.map((item) => [item.id, item]));
  return [...byId.values()].sort((a, b) => a.name.localeCompare(b.name, "ru"));
}

function Draggable({
  id,
  disabled,
  children,
}: {
  id: string;
  disabled: boolean;
  children: ReactNode;
}) {
  const { setNodeRef, listeners, transform, isDragging } = useDraggable({ id, disabled });
  return (
    <div
      ref={setNodeRef}
      // Pointer listeners only: the card inside stays the single keyboard stop,
      // and the keyboard way to move a task is the status list in its window.
      {...listeners}
      style={
        transform
          ? {
              transform: `translate(${transform.x}px, ${transform.y}px)`,
              zIndex: 10,
              position: "relative",
            }
          : undefined
      }
      className={isDragging ? "opacity-80" : undefined}
      data-draggable={disabled ? "no" : "yes"}
    >
      {children}
    </div>
  );
}

function Column({
  status,
  count,
  highlight,
  addLabel,
  onAdd,
  top,
  folded,
  foldLabel,
  onFold,
  children,
}: {
  /** On a phone the column is a section that folds (D064); wider, it never does. */
  folded: boolean;
  foldLabel: string;
  onFold: () => void;
  status: Status;
  count: number;
  highlight: boolean;
  /** Shown under the heading, above the cards (the filter of the finished column). */
  top?: ReactNode;
  /** With both, the column ends with a button that starts a new task. */
  addLabel?: string;
  onAdd?: () => void;
  children: ReactNode;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: status.id });
  return (
    <section
      ref={setNodeRef}
      aria-labelledby={`column-${status.id}`}
      data-category={status.category}
      className={`theme board-column flex w-full flex-col gap-2.5 p-2.5 md:w-auto md:max-w-72 md:min-w-56 md:flex-1 md:basis-0 ${isOver && highlight ? "outline-3 outline-white" : ""}`}
    >
      <h2
        id={`column-${status.id}`}
        className="flex items-center justify-between gap-2 px-1.5 pt-1 text-base font-semibold"
      >
        {status.name}
        <span className="flex items-center gap-1 font-normal text-muted-foreground">
          {count}
          <button
            type="button"
            aria-expanded={!folded}
            aria-label={foldLabel}
            onClick={onFold}
            className="-my-2 -mr-1.5 flex size-11 items-center justify-center rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring md:hidden"
          >
            <Icon name={folded ? "chevronRight" : "chevronDown"} className="size-5" />
          </button>
        </span>
      </h2>
      {/* Folding is a phone matter: from the tablet width up the column is always whole. */}
      <div className={folded ? "hidden md:contents" : "contents"}>
        {top}
        {children}
        {onAdd && addLabel ? (
          <button
            type="button"
            onClick={onAdd}
            // Looks like a link under the cards; it opens the new-task window.
            className="flex min-h-9 w-fit items-center gap-1.5 rounded px-1.5 text-left text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            <Icon name="plus" className="size-4" />
            {addLabel}
          </button>
        ) : null}
      </div>
    </section>
  );
}

export function TaskBoard({
  view,
  statuses,
  initialCards,
  initialTaskId,
  canCreate = false,
  canChooseDepartment = false,
  canSetToAnybody = false,
}: {
  /** Whether to offer "Новая задача" (D037: managers). The API checks again. */
  canCreate?: boolean;
  /** Creates tasks for departments (a manager and wider), not only "to anybody". */
  canChooseDepartment?: boolean;
  /** A department manager: the department list also offers "to anybody". */
  canSetToAnybody?: boolean;
  view: BoardView;
  statuses: Status[];
  initialCards: TaskCard[];
  /** A task to open at once (from a link). */
  initialTaskId?: string;
}) {
  const t = useTranslations("board");
  const [cards, setCards] = useState(initialCards);
  const [openId, setOpenId] = useState<string | null>(initialTaskId ?? null);
  const [creating, setCreating] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [error, setError] = useState<BoardError | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [draggingFrom, setDraggingFrom] = useState<string | null>(null);
  const [now] = useState(() => new Date());
  // A small movement starts a drag; a plain click still opens the card.
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));
  const isBoard = view === "mine" || view === "set" || view === "all";
  const firstStatusId = statuses.find((status) => status.category === "new")?.id;
  // Groups of the "in work" statuses the viewer has unfolded (project or department).
  const [unfolded, setUnfolded] = useState<ReadonlySet<string>>(new Set());
  // "Choose several": the chosen tasks are moved to another status at once.
  const [selecting, setSelecting] = useState(false);
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [bulkStatus, setBulkStatus] = useState("");
  const [bulkBusy, setBulkBusy] = useState(false);
  // The finished column narrowed to one department and/or project.
  const [doneDepartment, setDoneDepartment] = useState(ANY);
  const [doneProject, setDoneProject] = useState(ANY);
  const canSelect = view === "mine" || view === "all";
  // D064, on a phone: the statuses are sections of one list. The finished and
  // the cancelled ones start folded; the choice is kept while the page is open.
  const [folded, setFolded] = useState<ReadonlySet<string>>(
    () =>
      new Set(
        statuses
          .filter((status) => status.category === "completed" || status.category === "cancelled")
          .map((status) => status.id),
      ),
  );
  // The task whose status is being chosen from the list (the phone's way to move it).
  const [statusFor, setStatusFor] = useState<string | null>(null);
  const movable = view !== "set" && !selecting;

  function toggleFolded(statusId: string) {
    setFolded((current) => {
      const next = new Set(current);
      if (!next.delete(statusId)) {
        next.add(statusId);
      }
      return next;
    });
  }

  /** A card and, on a phone, the button that moves it to another status. */
  function cardRow(card: TaskCard, status: Status) {
    return (
      <Draggable key={card.id} id={card.id} disabled={!movable}>
        <div className="flex items-stretch gap-1.5">
          <div className="min-w-0 flex-1">
            <TaskCardView
              card={card}
              onOpen={setOpenId}
              now={now}
              showProject={status.show_project}
              selected={selected.has(card.id)}
              onToggle={selecting ? toggleSelected : undefined}
            />
          </div>
          {movable ? (
            <button
              type="button"
              // Named without the title: the card beside it is the button that carries it.
              aria-label={t("changeStatus")}
              onClick={() => setStatusFor(card.id)}
              className="theme flex w-11 shrink-0 items-center justify-center rounded-xl bg-card text-primary shadow-(--shadow-card) focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring md:hidden"
            >
              <Icon name="set" className="size-5" />
            </button>
          ) : null}
        </div>
      </Draggable>
    );
  }
  // D061: the whole screen narrowed to the tasks of one assignee.
  const [onlyAssignee, setOnlyAssignee] = useState(ANY);
  const people = uniqueNamed(cards.map((card) => card.assignee));
  const assigneeFilter = people.some((one) => one.id === onlyAssignee) ? onlyAssignee : ANY;
  const shown =
    assigneeFilter === ANY ? cards : cards.filter((card) => card.assignee.id === assigneeFilter);

  function toggleSelected(taskId: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (!next.delete(taskId)) {
        next.add(taskId);
      }
      return next;
    });
  }

  function stopSelecting() {
    setSelecting(false);
    setSelected(new Set());
    setBulkStatus("");
  }

  /** Move every chosen task to one status; say how many moved and how many could not. */
  async function moveSelected() {
    if (!bulkStatus || selected.size === 0) {
      return;
    }
    setBulkBusy(true);
    setError(null);
    setNotice(null);
    let done = 0;
    let failed = 0;
    for (const card of cards.filter((item) => selected.has(item.id))) {
      if (card.status_id === bulkStatus) {
        continue; // already there
      }
      if (!canMove(statuses, card.status_id, bulkStatus)) {
        failed += 1;
        continue;
      }
      const result = await callApi(`${API_PATHS.tasks}/${card.id}/transitions`, {
        method: "POST",
        body: { status_id: bulkStatus, version: card.version },
      });
      if (result.ok) {
        done += 1;
      } else {
        failed += 1;
      }
    }
    setBulkBusy(false);
    stopSelecting();
    setNotice({ kind: "moved", done, failed });
    await reload();
  }

  function toggleGroup(key: string) {
    setUnfolded((current) => {
      const next = new Set(current);
      if (!next.delete(key)) {
        next.add(key);
      }
      return next;
    });
  }

  // The open task is part of the address, so it can be bookmarked and sent as a link.
  useEffect(() => {
    const url = new URL(window.location.href);
    if (openId) {
      url.searchParams.set("task", openId);
    } else {
      url.searchParams.delete("task");
    }
    window.history.replaceState(null, "", url);
  }, [openId]);

  async function reload(): Promise<TaskList["results"] | null> {
    const result = await callApi<TaskList>(`${API_PATHS.tasks}?view=${view}`, { method: "GET" });
    if (result.ok) {
      setCards(result.data.results);
      return result.data.results;
    }
    return null;
  }

  async function move(taskId: string, toStatusId: string) {
    const card = cards.find((item) => item.id === taskId);
    if (!card) {
      return;
    }
    if (!canMove(statuses, card.status_id, toStatusId)) {
      if (card.status_id !== toStatusId) {
        setError("transition_not_allowed");
      }
      return;
    }
    const before = cards;
    setError(null);
    setCards(moveCard(cards, statuses, taskId, toStatusId)); // optimistic
    const result = await callApi(`${API_PATHS.tasks}/${taskId}/transitions`, {
      method: "POST",
      body: { status_id: toStatusId, version: card.version },
    });
    if (!result.ok) {
      setCards(before); // the server refused: put the card back
      setError(
        (BOARD_ERRORS as readonly string[]).includes(result.code)
          ? (result.code as BoardError)
          : "unavailable",
      );
      return;
    }
    const target = statuses.find((status) => status.id === toStatusId);
    if (target?.category === "completed") {
      setNotice({ kind: "completed" });
    }
    if (target?.group_by_project) {
      // The moved card must not seem to vanish into a folded group.
      setUnfolded((current) => new Set(current).add(`${toStatusId}:${groupKey(card)}`));
    }
    await reload();
  }

  function onDragEnd(event: DragEndEvent) {
    setDraggingFrom(null);
    if (event.over) {
      void move(String(event.active.id), String(event.over.id));
    }
  }

  function onCreated(created: TaskCreated) {
    setCreating(false);
    setRequesting(false);
    setNotice(null);
    void reload().then((list) => {
      // Set to somebody else: it is not on this screen, so say where it went.
      if (list !== null && !list.some((card) => card.id === created.id)) {
        setNotice({ kind: "createdForOther", title: created.title });
      }
    });
  }

  const statusCard = statusFor ? (cards.find((card) => card.id === statusFor) ?? null) : null;

  return (
    <div className="flex min-h-dvh flex-col gap-4 p-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">{t(`titles.${view}`)}</h1>
        {people.length > 1 || (isBoard && (canCreate || canSelect)) ? (
          <div className="flex flex-wrap gap-2">
            {people.length > 1 ? (
              <select
                aria-label={t("filterAssignee")}
                value={assigneeFilter}
                onChange={(event) => setOnlyAssignee(event.target.value)}
                className="theme h-10 max-w-60 rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
              >
                <option value={ANY}>{t("allAssignees")}</option>
                {people.map((one) => (
                  <option key={one.id} value={one.id}>
                    {one.name}
                  </option>
                ))}
              </select>
            ) : null}
            {isBoard && canSelect && cards.length > 0 ? (
              <button
                type="button"
                aria-pressed={selecting}
                onClick={() => (selecting ? stopSelecting() : setSelecting(true))}
                className="h-10 rounded-lg border border-border bg-muted px-4 text-sm font-medium backdrop-blur hover:bg-white/25 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
              >
                {t(selecting ? "selectCancel" : "selectSeveral")}
              </button>
            ) : null}
            {isBoard && canCreate && canChooseDepartment ? (
              <button
                type="button"
                onClick={() => setRequesting(true)}
                className="h-10 rounded-lg border border-border bg-muted px-4 text-sm font-medium backdrop-blur hover:bg-white/25 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
              >
                {t("newRequest")}
              </button>
            ) : null}
            {isBoard && canCreate ? (
              <button
                type="button"
                onClick={() => setCreating(true)}
                className="h-10 rounded-lg bg-white px-4 text-sm font-semibold text-[#2c2556] shadow-md hover:bg-white/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
              >
                {t("newTask")}
              </button>
            ) : null}
          </div>
        ) : null}
      </header>

      {selecting ? (
        <div
          role="group"
          aria-label={t("selectSeveral")}
          className="theme flex flex-wrap items-center gap-3 rounded-lg bg-background px-3 py-2 text-sm shadow-md"
        >
          <span>{t("selectedCount", { count: selected.size })}</span>
          <label className="flex items-center gap-2">
            {t("moveTo")}
            <select
              value={bulkStatus}
              onChange={(event) => setBulkStatus(event.target.value)}
              className="h-9 rounded-md border border-border bg-background px-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <option value="">{t("chooseStatus")}</option>
              {statuses.map((status) => (
                <option key={status.id} value={status.id}>
                  {status.name}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            disabled={bulkBusy || !bulkStatus || selected.size === 0}
            onClick={() => void moveSelected()}
            className="h-9 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60"
          >
            {t("moveSelected")}
          </button>
          <span className="text-xs text-muted-foreground">{t("selectHint")}</span>
        </div>
      ) : null}

      {error ? (
        <p
          role="alert"
          className="theme rounded-lg border border-danger bg-background px-3 py-2 text-sm text-danger"
        >
          {t(`errors.${error}`)}
        </p>
      ) : null}
      {notice ? (
        <p role="status" className="theme rounded-lg bg-background px-3 py-2 text-sm shadow-md">
          {notice.kind === "completed"
            ? t("completedNotice")
            : notice.kind === "moved"
              ? t(notice.failed > 0 ? "movedPartly" : "movedAll", {
                  done: notice.done,
                  failed: notice.failed,
                })
              : t("createdForOther", { title: notice.title })}
        </p>
      ) : null}

      {isBoard ? (
        statuses.length === 0 ? (
          <p className="text-muted-foreground">{t("noStatuses")}</p>
        ) : (
          <>
            {cards.length === 0 ? (
              <p className="text-muted-foreground">
                {t(canCreate ? "emptyBoard" : "emptyBoardReadOnly")}
              </p>
            ) : null}
            <DndContext
              sensors={sensors}
              onDragStart={(event) =>
                setDraggingFrom(
                  cards.find((card) => card.id === String(event.active.id))?.status_id ?? null,
                )
              }
              onDragCancel={() => setDraggingFrom(null)}
              onDragEnd={onDragEnd}
            >
              <div className="quiet-scroll flex flex-1 flex-col gap-3 pb-3 md:flex-row md:items-start md:overflow-x-auto">
                {statuses.map((status) => {
                  const everyCard = shown.filter((card) => card.status_id === status.id);
                  // D059: the finished column can be narrowed to a department and a project.
                  const filterable = status.category === "completed" && everyCard.length > 0;
                  const departments = filterable
                    ? uniqueNamed(everyCard.map((c) => c.department))
                    : [];
                  const projects = filterable
                    ? uniqueNamed(everyCard.flatMap((c) => (c.project ? [c.project] : [])))
                    : [];
                  const inColumn = filterable
                    ? everyCard.filter(
                        (card) =>
                          (doneDepartment === ANY || card.department.id === doneDepartment) &&
                          (doneProject === ANY ||
                            (doneProject === NO_PROJECT
                              ? card.project === null
                              : card.project?.id === doneProject)),
                      )
                    : everyCard;
                  const allowed =
                    draggingFrom !== null && canMove(statuses, draggingFrom, status.id);
                  return (
                    <Column
                      key={status.id}
                      status={status}
                      count={inColumn.length}
                      highlight={allowed}
                      folded={folded.has(status.id)}
                      foldLabel={t(folded.has(status.id) ? "unfold" : "fold", {
                        name: status.name,
                      })}
                      onFold={() => toggleFolded(status.id)}
                      top={
                        filterable ? (
                          <div className="flex flex-col gap-1.5 px-0.5">
                            <select
                              aria-label={t("filterDepartment")}
                              value={
                                departments.some((d) => d.id === doneDepartment)
                                  ? doneDepartment
                                  : ANY
                              }
                              onChange={(event) => setDoneDepartment(event.target.value)}
                              className={smallField}
                            >
                              <option value={ANY}>{t("allDepartments")}</option>
                              {departments.map((department) => (
                                <option key={department.id} value={department.id}>
                                  {department.name}
                                </option>
                              ))}
                            </select>
                            <select
                              aria-label={t("filterProject")}
                              value={
                                doneProject === NO_PROJECT ||
                                projects.some((p) => p.id === doneProject)
                                  ? doneProject
                                  : ANY
                              }
                              onChange={(event) => setDoneProject(event.target.value)}
                              className={smallField}
                            >
                              <option value={ANY}>{t("allProjects")}</option>
                              <option value={NO_PROJECT}>{t("noProject")}</option>
                              {projects.map((project) => (
                                <option key={project.id} value={project.id}>
                                  {project.name}
                                </option>
                              ))}
                            </select>
                          </div>
                        ) : undefined
                      }
                      // New tasks start in the first "to do" status: the button
                      // stands in the column where the task will appear.
                      addLabel={t("newTask")}
                      onAdd={
                        canCreate && status.id === firstStatusId
                          ? () => setCreating(true)
                          : undefined
                      }
                    >
                      {status.group_by_project && status.show_project
                        ? // The administrator set this status to be divided by
                          // project: a folded list of the projects (and the
                          // department's own tasks); a click unfolds the tasks.
                          groupCards(inColumn).map((group) => {
                            const key = `${status.id}:${group.key}`;
                            const open = unfolded.has(key);
                            return (
                              <section
                                key={group.key}
                                className="flex flex-col gap-2 rounded-lg bg-background/55 p-1.5"
                              >
                                <h3>
                                  <button
                                    type="button"
                                    aria-expanded={open}
                                    onClick={() => toggleGroup(key)}
                                    className="flex min-h-9 w-full items-center justify-between gap-2 rounded px-1 text-left text-sm font-medium hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                                  >
                                    <span className="break-words">
                                      <span aria-hidden="true" className="text-muted-foreground">
                                        {open ? "▾" : "▸"}{" "}
                                      </span>
                                      <span className="font-normal text-muted-foreground">
                                        {t(group.isProject ? "projectPrefix" : "departmentPrefix")}
                                      </span>{" "}
                                      {group.name}
                                    </span>
                                    <span className="font-normal text-muted-foreground">
                                      {group.cards.length}
                                    </span>
                                  </button>
                                </h3>
                                {open ? group.cards.map((card) => cardRow(card, status)) : null}
                              </section>
                            );
                          })
                        : inColumn.map((card) => cardRow(card, status))}
                      {inColumn.length === 0 ? (
                        <p className="px-1 py-3 text-xs text-muted-foreground">
                          {everyCard.length > 0
                            ? t("filterEmpty")
                            : status.category === "completed"
                              ? t("dropToComplete")
                              : t("emptyColumn")}
                        </p>
                      ) : null}
                    </Column>
                  );
                })}
              </div>
            </DndContext>
            <p className="hidden text-xs text-muted-foreground md:block">{t("dragHint")}</p>
          </>
        )
      ) : cards.length === 0 ? (
        <p className="text-muted-foreground">{t("emptyList")}</p>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {shown.map((card) => (
            <li key={card.id}>
              <TaskCardView card={card} onOpen={setOpenId} now={now} />
            </li>
          ))}
        </ul>
      )}

      {statusCard ? (
        <>
          <button
            type="button"
            aria-label={t("statusClose")}
            onClick={() => setStatusFor(null)}
            className="fixed inset-0 z-40 bg-black/50 md:hidden"
          />
          <div
            role="dialog"
            aria-labelledby="status-sheet-title"
            className="theme fixed inset-x-0 bottom-0 z-50 flex max-h-[80dvh] flex-col gap-2 overflow-y-auto rounded-t-2xl border-t border-border bg-background p-4 pb-[calc(1rem+env(safe-area-inset-bottom))] shadow-2xl md:hidden"
          >
            <h2 id="status-sheet-title" className="text-base font-semibold">
              {t("moveTo")}
            </h2>
            <p className="text-sm break-words text-muted-foreground">{statusCard.title}</p>
            {statuses
              .filter(
                (status) =>
                  status.id === statusCard.status_id ||
                  canMove(statuses, statusCard.status_id, status.id),
              )
              .map((status) => {
                const current = status.id === statusCard.status_id;
                return (
                  <button
                    key={status.id}
                    type="button"
                    aria-pressed={current}
                    disabled={current}
                    onClick={() => {
                      setStatusFor(null);
                      void move(statusCard.id, status.id);
                    }}
                    className={`flex min-h-12 items-center justify-between gap-3 rounded-xl border px-3.5 text-left text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring ${current ? "border-primary bg-muted font-semibold" : "border-border"}`}
                  >
                    {status.name}
                    {current ? (
                      <span className="text-xs font-normal text-muted-foreground">
                        {t("statusNow")}
                      </span>
                    ) : null}
                  </button>
                );
              })}
          </div>
        </>
      ) : null}
      {openId ? (
        <TaskModal
          key={openId}
          taskId={openId}
          statuses={statuses}
          onClose={() => setOpenId(null)}
          onChanged={() => void reload()}
        />
      ) : null}
      {creating ? (
        <NewTaskDialog
          toAnybody={!canChooseDepartment}
          offerAnybody={canSetToAnybody}
          onClose={() => setCreating(false)}
          onCreated={onCreated}
        />
      ) : null}
      {requesting ? (
        <NewRequestDialog onClose={() => setRequesting(false)} onCreated={onCreated} />
      ) : null}
    </div>
  );
}
