"use client";

import { API_PATHS, type AdJob, type AdSearch } from "@crm/contracts";
import { useFormatter, useTranslations } from "next-intl";
import { type FormEvent, useEffect, useState } from "react";

import { callApi } from "@/lib/api-client";

const MODES = [
  "exact_date",
  "date_range",
  "combined",
  "last_30_days",
  "last_90_days",
  "last_year",
  "custom_period",
  "full_history",
] as const;
type Mode = (typeof MODES)[number];
const EXTRA: readonly Mode[] = [
  "last_30_days",
  "last_90_days",
  "last_year",
  "custom_period",
  "full_history",
];
const ACTIVE = [
  "queued",
  "running",
  "pause_requested",
  "paused",
  "waiting_rate_limit",
  "cancel_requested",
] as const;
const STATUSES = [...ACTIVE, "completed", "completed_with_errors", "failed", "cancelled"] as const;
type Status = (typeof STATUSES)[number];
const CHANNEL_ERRORS = [
  "not_found",
  "access_error",
  "forbidden",
  "check_error",
  "no_known_dates",
  "duplicate",
] as const;
type ChannelError = (typeof CHANNEL_ERRORS)[number];
const FAILURES = ["session_invalid", "not_configured", "internal_error"] as const;
type Failure = (typeof FAILURES)[number];
const POLL_MS = 3000;

const card = "theme flex min-w-0 flex-col gap-3 rounded-xl border border-border bg-background p-4";
const fieldClass =
  "h-10 rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const buttonClass =
  "inline-flex min-h-10 items-center justify-center rounded-lg border border-border px-4 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";
const primaryClass =
  "inline-flex h-10 w-fit items-center rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";

function oneOf<T extends string>(list: readonly T[], value: string, fallback: T): T {
  return (list as readonly string[]).includes(value) ? (value as T) : fallback;
}

/**
 * Starting a search and watching it (D069): the mode, real progress from the
 * server, pause / continue / cancel. One search at a time for the whole section.
 */
export function AdSearchRun({
  initial,
  onError,
  onJob,
  refresh = 0,
  phone,
}: {
  /**
   * How the block behaves on a phone (D070): the form is a sheet that comes up
   * from the bottom, and the block itself shows only what the search is doing.
   */
  phone?: {
    open: boolean;
    onClose: () => void;
    /** The block belongs to a tab that is not on screen. */
    hidden: boolean;
    selected: number;
    total: number;
    onChannels: () => void;
  };
  /** Changes when something outside changed the search's numbers: read them again. */
  refresh?: number;
  /** Told about the job whenever the server reports it. */
  onJob?: (job: AdJob | null) => void;
  initial: AdSearch;
  /** A refusal of the server, by its stable code; null clears it. */
  onError: (code: string | null) => void;
}) {
  const t = useTranslations("adSearch.search");
  const format = useFormatter();
  const [state, setState] = useState(initial);
  const [mode, setMode] = useState<Mode>("exact_date");
  const [extra, setExtra] = useState<Mode>("last_30_days");
  const [busy, setBusy] = useState(false);
  const job = state.job;
  useEffect(() => {
    onJob?.(job);
  }, [job, onJob]);
  const active = job !== null && (ACTIVE as readonly string[]).includes(job.status);
  const today = new Date().toISOString().slice(0, 10);

  // While a search is in progress, ask the server how far it is.
  useEffect(() => {
    if (!active) {
      return;
    }
    const timer = window.setInterval(() => {
      void callApi<AdSearch>(API_PATHS.adSearch, { method: "GET" }).then((result) => {
        if (result.ok) {
          setState(result.data);
        }
      });
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [active]);

  useEffect(() => {
    if (refresh === 0) {
      return;
    }
    void callApi<AdSearch>(API_PATHS.adSearch, { method: "GET" }).then((result) => {
      if (result.ok) {
        setState(result.data);
      }
    });
  }, [refresh]);

  async function send(path: string, body?: unknown): Promise<AdJob | null> {
    setBusy(true);
    onError(null);
    const result = await callApi<AdJob>(path, { method: "POST", body });
    setBusy(false);
    if (!result.ok) {
      onError(result.code);
      return null;
    }
    setState((current) => ({ ...current, job: result.data }));
    return result.data;
  }

  function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const number = (name: string) => Number(data.get(name) ?? 0) || 0;
    const limit = number("limit");
    const whole = mode === "full_history" || (mode === "combined" && extra === "full_history");
    const unlimited = whole && !limit;
    if (unlimited && !window.confirm(t("confirmUnlimited"))) {
      return;
    }
    const custom = mode === "custom_period" || (mode === "combined" && extra === "custom_period");
    void send(API_PATHS.adSearch, {
      mode,
      days_before: number("days_before"),
      days_after: number("days_after"),
      extra_period: mode === "combined" ? extra : null,
      date_from: custom ? String(data.get("date_from") ?? "") || null : null,
      date_to: custom ? String(data.get("date_to") ?? "") || null : null,
      native_ads: data.get("native_ads") === "on",
      max_posts_per_channel: limit || null,
      confirm_unlimited: unlimited,
    });
  }

  const steer = (action: "pause" | "resume" | "cancel") =>
    job ? void send(`${API_PATHS.adSearch}/${job.id}/${action}`) : undefined;
  const around = mode === "date_range" || mode === "combined";
  const custom = mode === "custom_period" || (mode === "combined" && extra === "custom_period");
  const accountError = state.account.error
    ? oneOf(["session_invalid", "not_configured"] as const, state.account.error, "session_invalid")
    : null;

  return (
    <section
      className={`${card} ${phone?.hidden ? "max-md:hidden" : ""}`}
      aria-labelledby="ad-run-title"
    >
      <h2 id="ad-run-title" className="text-base font-semibold">
        {t("title")}
      </h2>
      {!state.account.configured ? (
        <p className="rounded-lg border border-border px-3 py-2 text-sm text-muted-foreground">
          {t("notConfigured")}
        </p>
      ) : accountError ? (
        <p role="alert" className="rounded-lg border border-danger px-3 py-2 text-sm text-danger">
          {t(`accountError.${accountError}`)}
        </p>
      ) : null}

      <p className="text-xs text-muted-foreground">{t(state.account.ai ? "aiOn" : "aiOff")}</p>
      {phone && !job ? (
        <p className="text-sm text-muted-foreground md:hidden">{t("phoneEmpty")}</p>
      ) : null}
      {phone?.open && !active ? (
        <button
          type="button"
          aria-label={t("closeSheet")}
          onClick={phone.onClose}
          className="fixed inset-0 z-30 bg-black/55 md:hidden"
        />
      ) : null}
      {active ? null : (
        <form
          onSubmit={start}
          className={`flex flex-col gap-3 md:flex-row md:flex-wrap md:items-end ${
            phone
              ? `max-md:fixed max-md:inset-x-0 max-md:bottom-[calc(3.5rem+max(1rem,env(safe-area-inset-bottom)))] max-md:z-30 max-md:max-h-[78dvh] max-md:overflow-y-auto max-md:rounded-t-2xl max-md:border-t max-md:border-border max-md:bg-background max-md:p-4 max-md:shadow-2xl ${phone.open ? "" : "max-md:hidden"}`
              : ""
          }`}
        >
          {phone ? (
            <div className="flex items-center justify-between md:hidden">
              <h3 className="text-base font-semibold">{t("sheetTitle")}</h3>
              <button type="button" onClick={phone.onClose} className={buttonClass}>
                {t("close")}
              </button>
            </div>
          ) : null}
          {phone ? (
            <fieldset className="grid grid-cols-2 gap-2 md:hidden">
              <legend className="mb-1.5 text-xs text-muted-foreground">{t("where")}</legend>
              {MODES.map((one) => (
                <label
                  key={one}
                  className={`flex min-h-14 cursor-pointer flex-col justify-center rounded-xl border px-3 py-2 text-sm has-focus-visible:outline-2 has-focus-visible:outline-ring ${
                    mode === one ? "border-primary bg-primary/15" : "border-border"
                  }`}
                >
                  <input
                    type="radio"
                    name="phone_mode"
                    className="sr-only"
                    checked={mode === one}
                    onChange={() => setMode(one)}
                  />
                  <span className="font-medium">{t(`modeShort.${one}`)}</span>
                  <span className="text-xs text-muted-foreground">{t(`modeHint.${one}`)}</span>
                </label>
              ))}
            </fieldset>
          ) : null}
          <div className="flex flex-wrap items-end gap-3">
            <label
              className={`flex max-w-full min-w-0 flex-col gap-1 text-xs text-muted-foreground ${phone ? "max-md:hidden" : ""}`}
            >
              {t("mode")}
              <select
                value={mode}
                onChange={(event) => setMode(oneOf(MODES, event.target.value, "exact_date"))}
                className={`${fieldClass} max-w-full`}
              >
                {MODES.map((one) => (
                  <option key={one} value={one}>
                    {t(`modes.${one}`)}
                  </option>
                ))}
              </select>
            </label>
            {around ? (
              <>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                  {t("daysBefore")}
                  <input
                    type="number"
                    name="days_before"
                    min={0}
                    max={30}
                    defaultValue={1}
                    className={`${fieldClass} w-28`}
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                  {t("daysAfter")}
                  <input
                    type="number"
                    name="days_after"
                    min={0}
                    max={30}
                    defaultValue={1}
                    className={`${fieldClass} w-28`}
                  />
                </label>
              </>
            ) : null}
            {mode === "combined" ? (
              <label className="flex max-w-full min-w-0 flex-col gap-1 text-xs text-muted-foreground">
                {t("extraPeriod")}
                <select
                  value={extra}
                  onChange={(event) => setExtra(oneOf(EXTRA, event.target.value, "last_30_days"))}
                  className={`${fieldClass} max-w-full`}
                >
                  {EXTRA.map((one) => (
                    <option key={one} value={one}>
                      {t(`modes.${one}`)}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            {custom ? (
              <>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                  {t("dateFrom")}
                  <input type="date" name="date_from" max={today} required className={fieldClass} />
                </label>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                  {t("dateTo")}
                  <input type="date" name="date_to" max={today} required className={fieldClass} />
                </label>
              </>
            ) : null}
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              {t("limit")}
              <input
                type="number"
                name="limit"
                min={1}
                max={1000000}
                title={t("limitHint")}
                placeholder="—"
                className={`${fieldClass} w-36`}
              />
            </label>
          </div>
          <label className="flex items-center gap-2 text-sm md:min-h-10">
            <input
              type="checkbox"
              name="native_ads"
              defaultChecked
              className="size-5 accent-primary"
            />
            {t("nativeAds")}
          </label>
          {phone ? (
            <p className="text-xs text-muted-foreground md:hidden">
              {t("phoneChannels", { selected: phone.selected, total: phone.total })}{" "}
              <button type="button" onClick={phone.onChannels} className="underline">
                {t("phoneChange")}
              </button>
            </p>
          ) : null}
          <button
            type="submit"
            disabled={busy || !state.account.configured}
            className={`${primaryClass} max-md:h-12 max-md:w-full max-md:justify-center md:ml-auto`}
          >
            {t(busy ? "starting" : "start")}
          </button>
        </form>
      )}

      {job ? (
        <div
          className={`flex flex-col gap-2 border-border ${active ? "" : phone ? "md:border-t md:pt-3" : "border-t pt-3"}`}
        >
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span role="status" className="font-medium">
              {t(`status.${oneOf(STATUSES, job.status, "running" as Status)}`)}
            </span>
            <span className="text-xs text-muted-foreground">
              {t(`modes.${oneOf(MODES, job.mode, "exact_date")}`)} ·{" "}
              {t("startedBy", { name: job.started_by })} ·{" "}
              {format.dateTime(new Date(job.created_at), {
                dateStyle: "short",
                timeStyle: "short",
              })}
            </span>
          </div>
          {job.status === "waiting_rate_limit" && job.rate_limit_until ? (
            <p className="text-sm text-muted-foreground">
              {t("waitUntil", {
                time: format.dateTime(new Date(job.rate_limit_until), {
                  dateStyle: "short",
                  timeStyle: "short",
                }),
              })}
            </p>
          ) : null}
          {job.status === "failed" && job.error_code ? (
            <p role="alert" className="text-sm text-danger">
              {t(`failure.${oneOf(FAILURES, job.error_code, "internal_error" as Failure)}`)}
            </p>
          ) : null}
          {active && job.current_channel ? (
            <p className="text-sm text-muted-foreground break-all">
              {t("current", { channel: job.current_channel })}
            </p>
          ) : null}
          {job.channels_total > 0 ? (
            <progress
              value={job.channels_processed}
              max={job.channels_total}
              aria-label={t("channelsDone", {
                done: job.channels_processed,
                total: job.channels_total,
              })}
              className="h-2 w-full accent-primary"
            />
          ) : null}
          <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm tabular-nums">
            <li>
              {t("channelsDone", { done: job.channels_processed, total: job.channels_total })}
            </li>
            {job.dates_total > 0 ? (
              <li>{t("datesDone", { done: job.dates_processed, total: job.dates_total })}</li>
            ) : null}
            <li>{t("posts", { count: job.messages_processed })}</li>
            <li className="font-medium">{t("ads", { count: job.ads_found })}</li>
            <li>{t("possible", { count: job.possible_ads_found })}</li>
            {job.ai_checked > 0 ? <li>{t("aiChecked", { count: job.ai_checked })}</li> : null}
            {job.ai_failed > 0 ? (
              <li className="text-danger">{t("aiFailed", { count: job.ai_failed })}</li>
            ) : null}
            {job.errors_count > 0 ? (
              <li className="text-danger">{t("errorsCount", { count: job.errors_count })}</li>
            ) : null}
          </ul>
          {job.channel_errors.length > 0 ? (
            <div className="text-sm">
              <p className="text-muted-foreground">{t("channelErrors")}</p>
              <ul className="list-inside list-disc">
                {job.channel_errors.map((one, index) => (
                  <li key={`${one.channel}:${index}`} className="break-all">
                    {one.channel} —{" "}
                    {t(
                      `channelError.${oneOf(CHANNEL_ERRORS, one.code, "check_error" as ChannelError)}`,
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {active ? (
            <div className="flex flex-wrap gap-2">
              {job.status === "paused" || job.status === "pause_requested" ? (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => steer("resume")}
                  className={buttonClass}
                >
                  {t("resume")}
                </button>
              ) : (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => steer("pause")}
                  className={buttonClass}
                >
                  {t("pause")}
                </button>
              )}
              <button
                type="button"
                disabled={busy}
                onClick={() => window.confirm(t("confirmCancel")) && steer("cancel")}
                className={buttonClass}
              >
                {t("cancel")}
              </button>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
