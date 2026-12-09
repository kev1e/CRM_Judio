"use client";

import type { TaskCard as Card } from "@crm/contracts";
import { useFormatter, useTranslations } from "next-intl";

import { Avatar } from "@/components/avatar";
import { Icon } from "@/components/icons";
import { isOverdue } from "@/lib/tasks";

const priorityTone: Record<Card["priority"], string> = {
  low: "green",
  normal: "",
  high: "orange",
  urgent: "red",
};

/**
 * The card on the board shows exactly: title, priority, deadline, checkpoint
 * progress, department and assignee (D005). It is a button: opening the task is
 * the only action on it.
 */
export function TaskCardView({
  card,
  onOpen,
  now,
  showProject = true,
  selected,
  onToggle,
}: {
  /** In the "choose several" mode: whether this card is chosen… */
  selected?: boolean;
  /** …and what a click does instead of opening the task. */
  onToggle?: (taskId: string) => void;
  card: Card;
  onOpen: (taskId: string) => void;
  now: Date;
  /** False in a column whose status is set not to show projects. */
  showProject?: boolean;
}) {
  const t = useTranslations("board");
  const format = useFormatter();
  const overdue = isOverdue(card, now);
  const due = card.due_at
    ? format.dateTime(new Date(card.due_at), { day: "numeric", month: "short" })
    : null;
  const done = card.is_completed;

  return (
    <button
      type="button"
      onClick={() => (onToggle ? onToggle(card.id) : onOpen(card.id))}
      role={onToggle ? "checkbox" : undefined}
      aria-checked={onToggle ? Boolean(selected) : undefined}
      className={`theme flex w-full flex-col gap-2.5 rounded-xl bg-card p-3 text-left text-sm shadow-(--shadow-card) transition-shadow hover:shadow-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring ${selected ? "outline-2 outline-primary" : ""}`}
    >
      <span className="flex items-start gap-2">
        {onToggle ? (
          <span
            aria-hidden="true"
            className={`mt-0.5 flex size-[18px] shrink-0 items-center justify-center rounded border text-xs ${selected ? "border-primary bg-primary text-primary-foreground" : "border-muted-foreground"}`}
          >
            {selected ? "✓" : ""}
          </span>
        ) : (
          <Icon
            name={done ? "check" : "circle"}
            className={`mt-0.5 size-[18px] ${done ? "text-success" : "text-muted-foreground"}`}
          />
        )}
        <span className={`font-medium break-words ${done ? "text-muted-foreground" : ""}`}>
          {card.title}
        </span>
      </span>
      <span className="flex flex-wrap items-center gap-1.5 empty:hidden">
        {card.task_type === "request" ? (
          <span className="chip" data-tone="blue">
            <Icon name="request" className="size-3.5" />
            {t("request")}
          </span>
        ) : null}
        {card.priority === "normal" ? null : (
          <span className="chip" data-tone={priorityTone[card.priority]}>
            <Icon name="priority" className="size-3.5" />
            {t(`priority.${card.priority}`)}
          </span>
        )}
        {due ? (
          <span className="chip" data-tone={overdue ? "red" : undefined}>
            <Icon name="calendar" className="size-3.5" />
            {overdue ? t("overdue", { date: due }) : t("due", { date: due })}
          </span>
        ) : null}
        {card.is_deleted ? (
          <span className="chip">{t("deleted")}</span>
        ) : card.is_archived ? (
          <span className="chip">
            {card.is_completed ? t("archivedCompleted") : t("archivedManual")}
          </span>
        ) : null}
      </span>
      {card.checkpoints_total > 0 ? (
        <span className="flex items-center gap-2 text-xs text-muted-foreground">
          <span
            role="progressbar"
            aria-label={t("checkpointsLabel", {
              done: card.checkpoints_done,
              total: card.checkpoints_total,
            })}
            aria-valuemin={0}
            aria-valuemax={card.checkpoints_total}
            aria-valuenow={card.checkpoints_done}
            className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
          >
            <span
              className={`block h-full rounded-full ${card.checkpoints_done === card.checkpoints_total ? "bg-success" : "bg-muted-foreground/60"}`}
              style={{ width: `${(card.checkpoints_done / card.checkpoints_total) * 100}%` }}
            />
          </span>
          {t("checkpoints", { done: card.checkpoints_done, total: card.checkpoints_total })}
        </span>
      ) : null}
      <span className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
        <span className="truncate">
          {card.project && showProject
            ? `${card.project.name} · ${card.department.name}`
            : card.department.name}
        </span>
        <span className="flex min-w-0 items-center gap-1.5">
          <span className="truncate">{card.assignee.name}</span>
          <Avatar name={card.assignee.name} userId={card.assignee.id} />
        </span>
      </span>
    </button>
  );
}
