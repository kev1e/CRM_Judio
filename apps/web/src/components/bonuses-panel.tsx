"use client";

import { API_PATHS, type Bonus, type BonusList } from "@crm/contracts";
import { useFormatter, useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";

import { Avatar, Icon } from "@/components/icons";
import { callApi } from "@/lib/api-client";

const ERROR_KEYS = [
  "invalid_bonus_reason",
  "invalid_bonus_date",
  "bonus_to_self",
  "employee_not_found",
  "validation_error",
  "permission_denied",
  "unavailable",
] as const;
type ErrorKey = (typeof ERROR_KEYS)[number];

function toErrorKey(code: string): ErrorKey {
  return (ERROR_KEYS as readonly string[]).includes(code) ? (code as ErrorKey) : "unavailable";
}

const fieldClass =
  "h-10 w-full rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const buttonClass =
  "inline-flex h-10 items-center gap-2 rounded-lg border border-border px-4 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";
const primaryClass =
  "inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";

function today(): string {
  const now = new Date();
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function newestFirst(a: Bonus, b: Bonus): number {
  return b.awarded_on.localeCompare(a.awarded_on) || b.created_at.localeCompare(a.created_at);
}

/**
 * Bonuses: when and what for. Everybody reads what the server gives them — an
 * employee their own, a manager those of the managed departments. The button
 * that adds one is there only for somebody who may give bonuses.
 */
export function BonusesPanel({ initial }: { initial: BonusList }) {
  const t = useTranslations("bonuses");
  const format = useFormatter();
  const [bonuses, setBonuses] = useState(initial.results);
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ErrorKey | null>(null);
  const [added, setAdded] = useState(false);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    setAdded(false);
    try {
      const result = await callApi<Bonus>(API_PATHS.bonuses, {
        method: "POST",
        body: {
          employee_id: String(data.get("employee_id") ?? ""),
          awarded_on: String(data.get("awarded_on") ?? ""),
          reason: String(data.get("reason") ?? ""),
        },
      });
      if (!result.ok) {
        setError(toErrorKey(result.code));
        return;
      }
      setBonuses((current) => [result.data, ...current].sort(newestFirst));
      setAdding(false);
      setAdded(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-5">
      {error ? (
        <p role="alert" className="rounded-lg border border-danger px-3 py-2 text-sm text-danger">
          {t(`errors.${error}`)}
        </p>
      ) : null}
      {added ? (
        <p role="status" className="rounded-lg border border-border bg-surface px-3 py-2 text-sm">
          {t("added")}
        </p>
      ) : null}

      {initial.can_award && !adding ? (
        <div>
          <button type="button" onClick={() => setAdding(true)} className={primaryClass}>
            <Icon name="plus" />
            {t("add")}
          </button>
        </div>
      ) : null}

      {initial.can_award && adding ? (
        <form
          onSubmit={(event) => void add(event)}
          aria-label={t("formTitle")}
          className="flex flex-col gap-4 rounded-2xl border border-border p-4"
        >
          <h2 className="text-lg font-semibold">{t("formTitle")}</h2>
          <div className="grid gap-4 sm:grid-cols-[2fr_1fr]">
            <label className="flex flex-col gap-1 text-sm font-medium">
              {t("employee")}
              <select name="employee_id" required defaultValue="" className={fieldClass}>
                <option value="" disabled>
                  {t("chooseEmployee")}
                </option>
                {initial.candidates.map((one) => (
                  <option key={one.id} value={one.id}>
                    {one.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-sm font-medium">
              {t("date")}
              <input
                type="date"
                name="awarded_on"
                required
                defaultValue={today()}
                max={today()}
                className={fieldClass}
              />
            </label>
          </div>
          <label className="flex flex-col gap-1 text-sm font-medium">
            {t("reason")}
            <textarea
              name="reason"
              required
              maxLength={500}
              rows={3}
              placeholder={t("reasonPlaceholder")}
              className={`${fieldClass} h-auto py-2`}
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={busy} className={primaryClass}>
              {t("save")}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setAdding(false);
                setError(null);
              }}
              className={buttonClass}
            >
              {t("cancel")}
            </button>
          </div>
        </form>
      ) : null}

      {bonuses.length === 0 ? (
        <p className="text-muted-foreground">{t("empty")}</p>
      ) : (
        <div className="quiet-scroll overflow-x-auto rounded-2xl border border-border">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">
                  {t("columns.date")}
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  {t("columns.employee")}
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  {t("columns.reason")}
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  {t("columns.by")}
                </th>
              </tr>
            </thead>
            <tbody>
              {bonuses.map((bonus) => (
                <tr key={bonus.id} className="border-t border-border align-top">
                  <td className="px-4 py-3 whitespace-nowrap tabular-nums">
                    {format.dateTime(new Date(`${bonus.awarded_on}T00:00:00`), {
                      dateStyle: "long",
                    })}
                  </td>
                  <td className="px-4 py-3">
                    <span className="flex items-center gap-2">
                      <Avatar name={bonus.employee.name} className="size-7 text-[0.65rem]" />
                      {bonus.employee.name}
                    </span>
                  </td>
                  <td className="px-4 py-3">{bonus.reason}</td>
                  <td className="px-4 py-3 text-muted-foreground">{bonus.awarded_by.name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
