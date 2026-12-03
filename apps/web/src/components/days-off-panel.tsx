"use client";

import { API_PATHS, type DayOffGroup, type DayOffMark, type DayOffTable } from "@crm/contracts";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";

import { Avatar } from "@/components/avatar";
import { callApi } from "@/lib/api-client";

const ERROR_KEYS = [
  "day_off_in_past",
  "day_off_too_far",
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

/**
 * The month of days off, like a sheet with checkboxes: a row per person, a
 * column per day. Everybody ticks only their own row; the rest is read-only.
 * The server decides whose rows the viewer gets.
 */
export function DaysOffPanel({ initial }: { initial: DayOffTable }) {
  const t = useTranslations("daysOff");
  const format = useFormatter();
  const days = daysOf(initial);
  const [mine, setMine] = useState<ReadonlySet<string>>(() => {
    const own = initial.groups
      .flatMap((group) => group.people)
      .find((one) => one.id === initial.me);
    return new Set(own?.days ?? []);
  });
  const [saving, setSaving] = useState<ReadonlySet<string>>(new Set());
  const [error, setError] = useState<ErrorKey | null>(null);

  function put(day: string, off: boolean) {
    setMine((current) => {
      const next = new Set(current);
      if (off) {
        next.add(day);
      } else {
        next.delete(day);
      }
      return next;
    });
  }

  async function toggle(day: string, off: boolean) {
    setError(null);
    // The tick shows at once; a refusal puts it back.
    put(day, off);
    setSaving((current) => new Set(current).add(day));
    const result = await callApi<DayOffMark>(API_PATHS.daysOff, {
      method: "POST",
      body: { day, off },
    });
    setSaving((current) => {
      const next = new Set(current);
      next.delete(day);
      return next;
    });
    if (!result.ok) {
      put(day, !off);
      setError(toErrorKey(result.code));
    }
  }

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
          <div className="overflow-x-auto rounded-xl border border-border">
            <table className="border-collapse text-sm" aria-label={groupTitle(group)}>
              <thead>
                <tr>
                  <th
                    scope="col"
                    className="sticky left-0 z-10 min-w-52 border-b border-border bg-card px-3 py-2 text-left font-medium"
                  >
                    {t("employee")}
                  </th>
                  {days.map((day) => (
                    <th
                      key={day.iso}
                      scope="col"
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
                  const off = own ? mine : new Set(person.days);
                  return (
                    <tr key={person.id} className={own ? "bg-muted/40" : undefined}>
                      <th
                        scope="row"
                        className="sticky left-0 z-10 border-b border-border bg-card px-3 py-1.5 text-left font-normal"
                      >
                        <span className="flex items-center gap-2">
                          <Avatar
                            name={person.name}
                            userId={person.id}
                            className="size-6 text-[10px]"
                          />
                          <span className="truncate">{person.name}</span>
                          {own && <span className="text-xs text-muted-foreground">{t("you")}</span>}
                        </span>
                      </th>
                      {days.map((day) => {
                        const locked = !own || day.iso < initial.today;
                        return (
                          <td
                            key={day.iso}
                            className={`border-b border-l border-border p-0 text-center ${
                              day.weekend ? "bg-muted" : ""
                            }`}
                          >
                            <input
                              type="checkbox"
                              className="size-4 align-middle accent-primary disabled:opacity-70"
                              checked={off.has(day.iso)}
                              disabled={locked || saving.has(day.iso)}
                              aria-label={t("cell", {
                                name: person.name,
                                day: format.dateTime(day.weekday, {
                                  day: "numeric",
                                  month: "long",
                                  timeZone: "UTC",
                                }),
                              })}
                              onChange={(event) => void toggle(day.iso, event.target.checked)}
                            />
                          </td>
                        );
                      })}
                      <td className="border-b border-l border-border px-3 text-center tabular-nums">
                        {off.size}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </div>
  );
}
