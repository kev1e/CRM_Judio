"use client";

import { API_PATHS, type AdChannel, type AdChannelList, type AdImport } from "@crm/contracts";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";

import { callApi, sendForm } from "@/lib/api-client";

const FILE_ERRORS = [
  "unsupported_format",
  "corrupted_file",
  "zip_bomb",
  "too_many_rows",
  "file_too_large",
  "empty_file",
  "no_channel_column",
  "date_order_required",
  "file_missing",
  "permission_denied",
  "unavailable",
] as const;
type FileError = (typeof FILE_ERRORS)[number];
const ROW_ERRORS = [
  "formula",
  "channel_missing",
  "invalid_format",
  "invite_link",
  "invalid_date",
] as const;
type RowError = (typeof ROW_ERRORS)[number];

/** What the person chose by hand; anything left out is decided by the server. */
type Choice = {
  sheet?: string;
  hasHeader?: boolean;
  channelCol?: number;
  dateCol?: number;
  dateOrder?: "dmy" | "mdy";
};

const card = "theme flex min-w-0 flex-col gap-3 rounded-xl border border-border bg-background p-4";
const fieldClass =
  "h-9 rounded-lg border border-border bg-background px-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const buttonClass =
  "inline-flex min-h-9 items-center justify-center rounded-lg border border-border px-3 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";
const primaryClass =
  "inline-flex h-10 w-fit items-center rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";

/**
 * «Поиск рекламы» (D069): channels and their known days from an .xlsx or .csv
 * file. The file is first only read: the person sees what was understood, can
 * point at the right columns, and then confirms. The server keeps no file, so
 * the same file is sent again to confirm.
 */
export function AdSearchImport({ onImported }: { onImported: (channels: AdChannel[]) => void }) {
  const t = useTranslations("adSearch.import");
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [choice, setChoice] = useState<Choice>({});
  const [shown, setShown] = useState<AdImport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<FileError | null>(null);

  async function send(target: File, chosen: Choice, confirm: boolean) {
    const form = new FormData();
    form.append("file", target);
    if (chosen.sheet !== undefined) {
      form.append("sheet", chosen.sheet);
    }
    if (chosen.hasHeader !== undefined) {
      form.append("has_header", String(chosen.hasHeader));
    }
    if (chosen.channelCol !== undefined) {
      form.append("channel_col", String(chosen.channelCol));
    }
    if (chosen.dateCol !== undefined) {
      form.append("date_col", String(chosen.dateCol));
    }
    if (chosen.dateOrder !== undefined) {
      form.append("date_order", chosen.dateOrder);
    }
    if (confirm) {
      form.append("confirm", "true");
    }
    setBusy(true);
    setError(null);
    const result = await sendForm<AdImport>(API_PATHS.adSearchImport, form);
    if (!result.ok) {
      setBusy(false);
      setError(
        (FILE_ERRORS as readonly string[]).includes(result.code)
          ? (result.code as FileError)
          : "unavailable",
      );
      return;
    }
    setShown(result.data);
    if (result.data.imported) {
      const list = await callApi<AdChannelList>(API_PATHS.adSearchChannels, { method: "GET" });
      if (list.ok) {
        onImported(list.data.results);
      }
    }
    setBusy(false);
  }

  function pick(next: File | null) {
    setFile(next);
    setChoice({});
    setShown(null);
    setError(null);
    if (next) {
      void send(next, {}, false);
    }
  }

  function change(patch: Choice) {
    // Another sheet has other columns: what was chosen for the old one is dropped.
    const next = patch.sheet !== undefined ? { sheet: patch.sheet } : { ...choice, ...patch };
    setChoice(next);
    if (file) {
      void send(file, next, false);
    }
  }

  function reset() {
    if (input.current) {
      input.current.value = "";
    }
    pick(null);
  }

  const done = shown?.imported ?? null;
  const columns = shown?.headers ?? [];
  const rowError = (code: string | null) =>
    t(
      `rowErrors.${(ROW_ERRORS as readonly string[]).includes(code ?? "") ? (code as RowError) : "invalid_format"}`,
    );

  return (
    <section className={card} aria-labelledby="ad-import-title">
      <h2 id="ad-import-title" className="text-base font-semibold">
        {t("title")}
      </h2>
      <p className="text-xs text-muted-foreground">{t("hint")}</p>
      <input
        ref={input}
        type="file"
        accept=".xlsx,.csv,.tsv,.txt"
        aria-label={t("file")}
        disabled={busy}
        onChange={(event) => pick(event.target.files?.[0] ?? null)}
        className="text-sm file:mr-3 file:h-9 file:rounded-lg file:border file:border-border file:bg-background file:px-3 file:text-sm"
      />
      {error ? (
        <p role="alert" className="text-sm text-danger">
          {t(`errors.${error}`)}
        </p>
      ) : null}

      {shown && !done ? (
        <>
          <div className="flex flex-wrap gap-3">
            {shown.sheets.length > 1 ? (
              <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                {t("sheet")}
                <select
                  className={fieldClass}
                  disabled={busy}
                  value={shown.mapping.sheet ?? ""}
                  onChange={(event) => change({ sheet: event.target.value })}
                >
                  {shown.sheets.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              {t("channelColumn")}
              <select
                className={fieldClass}
                disabled={busy}
                value={shown.mapping.channel_col ?? ""}
                onChange={(event) => change({ channelCol: Number(event.target.value) })}
              >
                {shown.mapping.channel_col === null ? <option value="">—</option> : null}
                {columns.map((name, index) => (
                  <option key={index} value={index}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              {t("dateColumn")}
              <select
                className={fieldClass}
                disabled={busy}
                value={shown.mapping.date_col ?? -1}
                onChange={(event) => change({ dateCol: Number(event.target.value) })}
              >
                <option value={-1}>{t("noDates")}</option>
                {columns.map((name, index) => (
                  <option key={index} value={index}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2 self-end pb-2 text-sm">
              <input
                type="checkbox"
                disabled={busy}
                checked={shown.mapping.has_header}
                onChange={(event) => change({ hasHeader: event.target.checked })}
              />
              {t("hasHeader")}
            </label>
          </div>

          {shown.needs_date_order || choice.dateOrder ? (
            <fieldset className="flex flex-col gap-1 text-sm">
              <legend className="text-sm text-danger">{t("dateOrder")}</legend>
              {(["dmy", "mdy"] as const).map((order) => (
                <label key={order} className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="ad-import-date-order"
                    disabled={busy}
                    checked={choice.dateOrder === order}
                    onChange={() => change({ dateOrder: order })}
                  />
                  {t(`dateOrders.${order}`)}
                </label>
              ))}
            </fieldset>
          ) : null}

          <p role="status" className="text-sm">
            {t("summary", {
              rows: shown.total_rows,
              channels: shown.unique_channels,
              dates: shown.unique_dates,
            })}
            {shown.duplicate_rows > 0 ? ` ${t("repeats", { count: shown.duplicate_rows })}` : ""}
            {shown.invalid_rows > 0 ? ` ${t("unread", { count: shown.invalid_rows })}` : ""}
          </p>

          {shown.preview.length > 0 ? (
            <div className="relative max-h-64 overflow-auto rounded-lg border border-border">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">{t("previewCaption")}</caption>
                <thead className="text-xs text-muted-foreground">
                  <tr>
                    <th scope="col" className="px-2 py-1.5 font-medium">
                      {t("row")}
                    </th>
                    <th scope="col" className="px-2 py-1.5 font-medium">
                      {t("channel")}
                    </th>
                    <th scope="col" className="px-2 py-1.5 font-medium">
                      {t("date")}
                    </th>
                    <th scope="col" className="px-2 py-1.5 font-medium">
                      {t("verdict")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {shown.preview.map((one) => (
                    <tr key={one.row} className="border-t border-border">
                      <td className="px-2 py-1.5 tabular-nums text-muted-foreground">{one.row}</td>
                      <td className="max-w-48 truncate px-2 py-1.5">{one.channel}</td>
                      <td className="px-2 py-1.5 whitespace-nowrap">{one.date}</td>
                      <td
                        className={`px-2 py-1.5 ${one.status === "invalid" ? "text-danger" : ""}`}
                      >
                        {one.status === "invalid"
                          ? rowError(one.error)
                          : t(one.status === "duplicate" ? "rowRepeat" : "rowOk")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}

          {shown.row_errors.length > 0 ? (
            <details className="text-sm">
              <summary className="cursor-pointer text-danger">
                {t("unreadTitle", { count: shown.invalid_rows })}
              </summary>
              <ul className="mt-1 list-inside list-disc text-danger">
                {shown.row_errors.map((one) => (
                  <li key={one.row} className="break-all">
                    {t("unreadRow", { row: one.row })}: {one.channel || one.date || "—"} —{" "}
                    {rowError(one.error)}
                  </li>
                ))}
              </ul>
            </details>
          ) : null}

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className={primaryClass}
              disabled={
                busy ||
                !file ||
                shown.valid_rows === 0 ||
                shown.mapping.channel_col === null ||
                shown.needs_date_order
              }
              onClick={() => (file ? void send(file, choice, true) : undefined)}
            >
              {t(busy ? "working" : "confirm", { count: shown.unique_channels })}
            </button>
            <button type="button" className={buttonClass} disabled={busy} onClick={reset}>
              {t("cancel")}
            </button>
          </div>
        </>
      ) : null}

      {done ? (
        <div role="status" className="flex flex-col gap-2 text-sm">
          <p>
            {t("done", {
              added: done.channels_added,
              existing: done.channels_existing,
              dates: done.dates_added,
            })}
            {done.dates_duplicates > 0
              ? ` ${t("doneRepeats", { count: done.dates_duplicates })}`
              : ""}
            {done.invalid_rows > 0 ? ` ${t("unread", { count: done.invalid_rows })}` : ""}
          </p>
          <button type="button" className={`${buttonClass} w-fit`} onClick={reset}>
            {t("another")}
          </button>
        </div>
      ) : null}
    </section>
  );
}
