"use client";

import { API_PATHS, type Sheet, type SheetList } from "@crm/contracts";
import { useTranslations } from "next-intl";
import { type FormEvent, useRef, useState } from "react";

import { Icon } from "@/components/icons";
import { callApi } from "@/lib/api-client";

const ERROR_KEYS = [
  "invalid_sheet_name",
  "invalid_sheet_url",
  "sheet_name_taken",
  "sheet_not_found",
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
const primaryClass =
  "inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";

/**
 * The «Таблицы» section: Google spreadsheets by name. A table opens in Google,
 * in a new tab — the CRM keeps only its name and address. Whoever the server
 * lets adds a table; one removes what one added (the administrator — any).
 */
export function SheetsPanel({ initial }: { initial: SheetList }) {
  const t = useTranslations("sheets");
  const [sheets, setSheets] = useState(initial.results);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ErrorKey | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    const result = await callApi<Sheet>(API_PATHS.sheets, {
      method: "POST",
      body: { name: String(data.get("name") ?? ""), url: String(data.get("url") ?? "") },
    });
    setBusy(false);
    if (!result.ok) {
      setError(toErrorKey(result.code));
      return;
    }
    setSheets((current) =>
      [...current, result.data].sort((a, b) => a.name.localeCompare(b.name, "ru")),
    );
    formRef.current?.reset();
  }

  async function remove(sheet: Sheet) {
    if (!window.confirm(t("confirmRemove", { name: sheet.name }))) {
      return;
    }
    setBusy(true);
    setError(null);
    const result = await callApi<undefined>(`${API_PATHS.sheets}/${sheet.id}`, {
      method: "DELETE",
    });
    setBusy(false);
    if (!result.ok) {
      setError(toErrorKey(result.code));
      return;
    }
    setSheets((current) => current.filter((item) => item.id !== sheet.id));
  }

  return (
    <div className="flex flex-col gap-6">
      {error !== null && (
        <p role="alert" className="rounded-lg border border-danger px-3 py-2 text-sm text-danger">
          {t(`errors.${error}`)}
        </p>
      )}

      {sheets.length === 0 ? (
        <p className="text-muted-foreground">{t("empty")}</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {sheets.map((sheet) => (
            <li
              key={sheet.id}
              className="flex flex-wrap items-center gap-3 rounded-2xl border border-border p-4"
            >
              <span className="inline-flex size-11 shrink-0 items-center justify-center rounded-xl border border-border">
                <Icon name="sheets" className="size-5" />
              </span>
              <span className="flex min-w-40 flex-1 flex-col">
                <span className="text-base font-semibold break-words">{sheet.name}</span>
                <span className="text-xs text-muted-foreground">
                  {t("addedBy", { name: sheet.added_by })}
                </span>
              </span>
              <a
                href={sheet.url}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={t("openLabel", { name: sheet.name })}
                className={primaryClass}
              >
                {t("open")}
              </a>
              {sheet.can_remove ? (
                <button
                  type="button"
                  disabled={busy}
                  aria-label={t("removeLabel", { name: sheet.name })}
                  onClick={() => void remove(sheet)}
                  className="inline-flex h-10 items-center rounded-lg border border-border px-3 text-sm hover:bg-muted hover:text-danger focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60"
                >
                  {t("remove")}
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      )}

      {initial.can_manage ? (
        <form
          ref={formRef}
          onSubmit={add}
          aria-label={t("addTitle")}
          className="flex flex-col gap-3 rounded-2xl border border-border p-5"
        >
          <h2 className="text-lg font-semibold">{t("addTitle")}</h2>
          <label className="flex flex-col gap-1.5 text-sm font-medium">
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
          <label className="flex flex-col gap-1.5 text-sm font-medium">
            {t("urlLabel")}
            <input
              name="url"
              type="url"
              required
              maxLength={500}
              autoComplete="off"
              placeholder="https://docs.google.com/spreadsheets/d/…"
              className={fieldClass}
            />
          </label>
          <p className="text-xs text-muted-foreground">{t("hint")}</p>
          <button type="submit" disabled={busy} className={`${primaryClass} w-fit`}>
            <Icon name="plus" />
            {t("add")}
          </button>
        </form>
      ) : null}
    </div>
  );
}
