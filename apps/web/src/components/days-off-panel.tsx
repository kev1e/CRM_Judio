"use client";

import {
  API_PATHS,
  type DayOffGroup,
  type DayOffMark,
  type DayOffPerson,
  type DayOffSubstituteResult,
  type DayOffTable,
} from "@crm/contracts";
import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { Avatar } from "@/components/avatar";
import { Modal } from "@/components/modal";
import { callApi } from "@/lib/api-client";

const ERROR_KEYS = [
  "day_off_in_past",
  "day_off_too_far",
  "day_off_not_found",
  "employee_not_found",
  "substitute_not_reachable",
  "validation_error",
  "permission_denied",
  "unavailable",
] as const;
type ErrorKey = (typeof ERROR_KEYS)[number];

function toErrorKey(code: string): ErrorKey {
  return (ERROR_KEYS as readonly string[]).includes(code) ? (code as ErrorKey) : "unavailable";
}

const navClass =
  "inline-flex h-9 items-center rounded-lg border border-border px-3 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

const fieldClass =
  "h-10 w-full rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const primaryClass =
  "inline-flex h-9 items-center rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

const pad = (value: number) => String(value).padStart(2, "0");

/** `YYYY-MM` moved by a number of months. */
function shiftMonth(month: string, by: number): string {
  const [year, index] = month.split("-").map(Number);
  const moved = new Date(Date.UTC(year ?? 2000, (index ?? 1) - 1 + by, 1));
  return `${moved.getUTCFullYear()}-${pad(moved.getUTCMonth() + 1)}`;
}

type Day = { iso: string; number: number; weekday: Date; weekend: boolean };

function daysOf(table: DayOffTable): Day[] {
  const count = Number(table.last.slice(8, 10));
  return Array.from({ length: count }, (_, index) => {
    const iso = `${table.month}-${pad(index + 1)}`;
    const weekday = new Date(`${iso}T00:00:00Z`);
    const dayOfWeek = weekday.getUTCDay();
    return { iso, number: index + 1, weekday, weekend: dayOfWeek === 0 || dayOfWeek === 6 };
  });
}

type Named = { id: string; name: string };
/** Person → day off → who covers (null: nobody named). */
type Marks = Record<string, Record<string, Named | null>>;

function initialMarks(table: DayOffTable): Marks {
  const marks: Marks = {};
  for (const person of table.groups.flatMap((group) => group.people)) {
    const covers = new Map(person.substitutes.map((one) => [one.day, one]));
    marks[person.id] = Object.fromEntries(
      person.days.map((day) => {
        const who = covers.get(day);
        return [day, who ? { id: who.id, name: who.name } : null];
      }),
    );
  }
  return marks;
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

type Editing = { person: DayOffPerson; day: Day; candidates: Named[] };

/**
 * The month of days off, like a sheet with checkboxes: a row per person, a
 * column per day. Everybody ticks their own row, a manager also the rows of
 * the managed departments; the rest is read-only. Under a tick one may name who
 * covers for the person. The server decides whose rows the viewer gets and
 * which of them can be changed.
 */
export function DaysOffPanel({ initial }: { initial: DayOffTable }) {
  const t = useTranslations("daysOff");
  const format = useFormatter();
  const days = daysOf(initial);
  const [marks, setMarks] = useState<Marks>(() => initialMarks(initial));
  const [saving, setSaving] = useState<ReadonlySet<string>>(new Set());
  const [error, setError] = useState<ErrorKey | null>(null);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [chosen, setChosen] = useState("");

  function put(personId: string, day: string, value: Named | null | undefined) {
    setMarks((current) => {
      const row = { ...current[personId] };
      if (value === undefined) {
        delete row[day];
      } else {
        row[day] = value;
      }
      return { ...current, [personId]: row };
    });
  }

  function busy(key: string, on: boolean) {
    setSaving((current) => {
      const next = new Set(current);
      if (on) {
        next.add(key);
      } else {
        next.delete(key);
      }
      return next;
    });
  }

  async function toggle(personId: string, day: string, off: boolean) {
    const before = marks[personId]?.[day];
    const key = `${personId}:${day}`;
    setError(null);
    // The tick shows at once; a refusal puts it back.
    put(personId, day, off ? null : undefined);
    busy(key, true);
    const result = await callApi<DayOffMark>(API_PATHS.daysOff, {
      method: "POST",
      body: { employee_id: personId, day, off },
    });
    busy(key, false);
    if (!result.ok) {
      put(personId, day, before);
      setError(toErrorKey(result.code));
    }
  }

  async function saveSubstitute() {
    if (editing === null) {
      return;
    }
    const { person, day } = editing;
    const key = `${person.id}:${day.iso}`;
    setError(null);
    busy(key, true);
    const result = await callApi<DayOffSubstituteResult>(API_PATHS.daysOffSubstitute, {
      method: "POST",
      body: { employee_id: person.id, day: day.iso, substitute_id: chosen || null },
    });
    busy(key, false);
    setEditing(null);
    if (!result.ok) {
      setError(toErrorKey(result.code));
      return;
    }
    put(person.id, day.iso, result.data.substitute);
  }

  const dayName = (day: Day) =>
    format.dateTime(day.weekday, { day: "numeric", month: "long", timeZone: "UTC" });

  const title = format.dateTime(new Date(`${initial.first}T00:00:00Z`), {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });

  function groupTitle(group: DayOffGroup): string {
    if (group.kind === "other") {
      return t("groups.other");
    }
    return t(group.kind === "project" ? "groups.project" : "groups.department", {
      name: group.name,
    });
  }

  // On a narrow screen a month does not fit: start each table at today.
  useEffect(() => {
    document.querySelectorAll<HTMLElement>("[data-days-scroll]").forEach((box) => {
      const today = box.querySelector<HTMLElement>("[data-today]");
      const names = box.querySelector<HTMLElement>("thead th");
      if (today && names && box.scrollWidth > box.clientWidth) {
        box.scrollLeft = today.offsetLeft - names.offsetWidth;
      }
    });
  }, [initial.today, initial.month]);
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <a href={`/days-off?month=${shiftMonth(initial.month, -1)}`} className={navClass}>
          ← {t("previous")}
        </a>
        <h2 className="min-w-40 text-center text-lg font-medium first-letter:uppercase">{title}</h2>
        <a href={`/days-off?month=${shiftMonth(initial.month, 1)}`} className={navClass}>
          {t("next")} →
        </a>
        <a href="/days-off" className={navClass}>
          {t("current")}
        </a>
      </div>

      {error !== null && (
        <p role="alert" className="text-sm text-danger">
          {t(`errors.${error}`)}
        </p>
      )}

      {initial.groups.map((group) => (
        <section key={`${group.kind}:${group.id ?? ""}`} className="flex flex-col gap-2">
          <h3 className="text-base font-medium">{groupTitle(group)}</h3>
          <div data-days-scroll className="overflow-x-auto rounded-xl border border-border">
            <table className="border-collapse text-sm" aria-label={groupTitle(group)}>
              <thead>
                <tr>
                  <th
                    scope="col"
                    className="sticky left-0 z-10 max-w-32 min-w-32 border-b border-border bg-card px-2 py-2 text-left font-medium md:max-w-none md:min-w-52 md:px-3"
                  >
                    {t("employee")}
                  </th>
                  {days.map((day) => (
                    <th
                      key={day.iso}
                      scope="col"
                      data-today={day.iso === initial.today ? "" : undefined}
                      className={`w-9 min-w-9 border-b border-l border-border px-0 py-1 text-center font-normal ${
                        day.weekend ? "bg-muted text-danger" : ""
                      } ${day.iso === initial.today ? "outline-2 -outline-offset-2 outline-ring" : ""}`}
                    >
                      <span className="block text-sm font-medium">{day.number}</span>
                      <span className="block text-[10px] text-muted-foreground">
                        {format.dateTime(day.weekday, { weekday: "short", timeZone: "UTC" })}
                      </span>
                    </th>
                  ))}
                  <th
                    scope="col"
                    className="border-b border-l border-border px-3 py-2 text-center font-medium"
                  >
                    {t("total")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {group.people.map((person) => {
                  const own = person.id === initial.me;
                  const off = marks[person.id] ?? {};
                  const candidates = group.people.filter((one) => one.id !== person.id);
                  return (
                    <tr key={person.id} className={own ? "bg-muted/40" : undefined}>
                      <th
                        scope="row"
                        className="sticky left-0 z-10 max-w-32 border-b border-border bg-card px-2 py-1.5 text-left font-normal md:max-w-none md:px-3"
                      >
                        <span className="flex items-center gap-2">
                          <Avatar
                            name={person.name}
                            userId={person.id}
                            className="hidden size-6 text-[10px] md:inline-flex"
                          />
                          <span className="truncate">{person.name}</span>
                          {own && <span className="text-xs text-muted-foreground">{t("you")}</span>}
                        </span>
                      </th>
                      {days.map((day) => {
                        const key = `${person.id}:${day.iso}`;
                        const locked = !person.can_edit || day.iso < initial.today;
                        const marked = day.iso in off;
                        const cover = off[day.iso] ?? null;
                        const label = t("cell", { name: person.name, day: dayName(day) });
                        return (
                          <td
                            key={day.iso}
                            className={`h-11 border-b border-l border-border p-0 text-center align-middle ${
                              day.weekend ? "bg-muted" : ""
                            }`}
                          >
                            <input
                              type="checkbox"
                              className="size-4 align-middle accent-primary disabled:opacity-70"
                              checked={marked}
                              disabled={locked || saving.has(key)}
                              aria-label={label}
                              onChange={(event) =>
                                void toggle(person.id, day.iso, event.target.checked)
                              }
                            />
                            {marked && !locked && candidates.length > 0 ? (
                              <button
                                type="button"
                                className="mx-auto block h-4 min-w-6 rounded px-0.5 text-[10px] leading-4 text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
                                title={cover ? t("coveredBy", { name: cover.name }) : t("cover")}
                                aria-label={
                                  cover
                                    ? t("coverChange", { cell: label, name: cover.name })
                                    : t("coverChoose", { cell: label })
                                }
                                disabled={saving.has(key)}
                                onClick={() => {
                                  setChosen(
                                    cover && candidates.some((one) => one.id === cover.id)
                                      ? cover.id
                                      : "",
                                  );
                                  setEditing({ person, day, candidates });
                                }}
                              >
                                {cover ? initials(cover.name) : "+"}
                              </button>
                            ) : (
                              cover && (
                                <span
                                  className="block text-[10px] leading-4 text-muted-foreground"
                                  title={t("coveredBy", { name: cover.name })}
                                >
                                  <span aria-hidden="true">{initials(cover.name)}</span>
                                  <span className="sr-only">
                                    {t("coveredBy", { name: cover.name })}
                                  </span>
                                </span>
                              )
                            )}
                          </td>
                        );
                      })}
                      <td className="border-b border-l border-border px-3 text-center tabular-nums">
                        {Object.keys(off).filter((day) => day.startsWith(initial.month)).length}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ))}

      {editing !== null && (
        <Modal labelledBy="cover-title" onClose={() => setEditing(null)}>
          <h2 id="cover-title" className="text-xl font-semibold">
            {t("coverTitle")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t("coverFor", { name: editing.person.name, day: dayName(editing.day) })}
          </p>
          <label className="flex flex-col gap-1.5 text-sm">
            {t("coverField")}
            <select
              className={fieldClass}
              value={chosen}
              onChange={(event) => setChosen(event.target.value)}
            >
              <option value="">{t("coverNobody")}</option>
              {editing.candidates.map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
            </select>
          </label>
          <p className="text-xs text-muted-foreground">{t("coverHint")}</p>
          <div className="flex gap-2">
            <button type="button" className={primaryClass} onClick={() => void saveSubstitute()}>
              {t("save")}
            </button>
            <button type="button" className={navClass} onClick={() => setEditing(null)}>
              {t("cancel")}
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
