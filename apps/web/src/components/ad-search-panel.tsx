"use client";

import {
  API_PATHS,
  type AdChannel,
  type AdChannelsAdded,
  type AdJob,
  type AdSearch,
} from "@crm/contracts";
import { useFormatter, useTranslations } from "next-intl";
import { type FormEvent, useCallback, useRef, useState } from "react";

import { AdSearchImport } from "@/components/ad-search-import";
import { AdSearchResults } from "@/components/ad-search-results";
import { AdSearchRun } from "@/components/ad-search-run";
import { Icon } from "@/components/icons";
import { callApi } from "@/lib/api-client";

const ERROR_KEYS = [
  "permission_denied",
  "invalid_ad_dates",
  "ad_channel_not_found",
  "ad_date_not_found",
  "invalid_period",
  "confirm_unlimited",
  "telegram_not_connected",
  "job_already_active",
  "no_channels",
  "no_known_dates",
  "invalid_job_state",
  "ad_job_not_found",
  "ad_result_not_found",
  "invalid_ad_verdict",
  "invalid_ad_filter",
  "validation_error",
  "unavailable",
] as const;
type ErrorKey = (typeof ERROR_KEYS)[number];
const INVALID_CODES = ["empty", "invalid_format", "invite_link"] as const;
type InvalidCode = (typeof INVALID_CODES)[number];
const STATUSES = ["pending", "ok", "not_found", "unavailable", "forbidden", "temp_error"] as const;
type Status = (typeof STATUSES)[number];

const ACTIVE_JOB = [
  "queued",
  "running",
  "pause_requested",
  "paused",
  "waiting_rate_limit",
  "cancel_requested",
];

function toErrorKey(code: string): ErrorKey {
  return (ERROR_KEYS as readonly string[]).includes(code) ? (code as ErrorKey) : "unavailable";
}

const card = "theme flex min-w-0 flex-col gap-3 rounded-xl border border-border bg-background p-4";
const fieldClass =
  "rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const buttonClass =
  "inline-flex min-h-9 items-center justify-center gap-1.5 rounded-lg border border-border px-3 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";
const primaryClass =
  "inline-flex h-10 w-fit items-center rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";

/**
 * «Поиск рекламы» (D069), the first part: the shared list of Telegram channels
 * and the days on which an advertisement is known to have been published.
 */
export function AdSearchPanel({ initial, search }: { initial: AdChannel[]; search: AdSearch }) {
  const t = useTranslations("adSearch");
  const format = useFormatter();
  const [channels, setChannels] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ErrorKey | null>(null);
  const [outcome, setOutcome] = useState<AdChannelsAdded | null>(null);
  const [job, setJob] = useState<AdJob | null>(search.job);
  // Counts a person's verdicts, so that the search block reads its numbers again.
  const [changes, setChanges] = useState(0);
  // On a phone (D070) the screen is two tabs, and a search is started from a sheet.
  const [tab, setTab] = useState<"results" | "channels">(search.job ? "results" : "channels");
  const [sheet, setSheet] = useState(false);
  const [tool, setTool] = useState<"add" | "import" | null>(null);
  const lastJob = useRef(search.job?.id ?? null);
  const follow = useCallback((next: AdJob | null) => {
    setJob(next);
    if (next && next.id !== lastJob.current) {
      // A search has just been started: show what it finds.
      lastJob.current = next.id;
      setSheet(false);
      setTab("results");
    }
  }, []);
  const report = useCallback((code: string | null) => setError(code ? toErrorKey(code) : null), []);
  const today = new Date().toISOString().slice(0, 10);

  const base = (id: string) => `${API_PATHS.adSearchChannels}/${id}`;
  const showDay = (day: string) =>
    format.dateTime(new Date(`${day}T00:00:00Z`), { dateStyle: "short", timeZone: "UTC" });

  function replace(updated: AdChannel) {
    setChannels((current) => current.map((one) => (one.id === updated.id ? updated : one)));
  }

  async function act<T>(run: () => ReturnType<typeof callApi<T>>): Promise<T | null> {
    setBusy(true);
    setError(null);
    const result = await run();
    setBusy(false);
    if (!result.ok) {
      setError(toErrorKey(result.code));
      return null;
    }
    return result.data ?? (true as T);
  }

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const text = String(new FormData(form).get("text") ?? "");
    if (!text.trim()) {
      return;
    }
    setOutcome(null);
    const result = await act(() =>
      callApi<AdChannelsAdded>(API_PATHS.adSearchChannels, { method: "POST", body: { text } }),
    );
    if (result) {
      setOutcome(result);
      setChannels((current) => [...current, ...result.added]);
      if (result.invalid.length === 0) {
        form.reset();
      }
    }
  }

  async function addDate(event: FormEvent<HTMLFormElement>, channel: AdChannel) {
    event.preventDefault();
    const form = event.currentTarget;
    const day = String(new FormData(form).get("day") ?? "");
    if (!day) {
      return;
    }
    const updated = await act(() =>
      callApi<AdChannel>(`${base(channel.id)}/dates`, { method: "POST", body: { days: [day] } }),
    );
    if (updated) {
      replace(updated);
      form.reset();
    }
  }

  const selected = channels.filter((one) => one.is_selected).length;
  const jobActive = job !== null && ACTIVE_JOB.includes(job.status);

  return (
    // On a wide screen (D071) everything is on one screen: the channels on the
    // left, the search and what it found on the right.
    <div className="flex flex-col gap-4 lg:grid lg:grid-cols-[22rem_minmax(0,1fr)] lg:items-start">
      {error ? (
        <p
          role="alert"
          className="theme rounded-lg lg:col-span-2 border border-danger bg-background px-3 py-2 text-sm text-danger"
        >
          {t(`errors.${error}`)}
        </p>
      ) : null}
      <div
        role="tablist"
        aria-label={t("phone.tabs")}
        className="theme flex rounded-xl border border-border bg-background p-1 md:hidden"
      >
        {(["results", "channels"] as const).map((one) => (
          <button
            key={one}
            type="button"
            role="tab"
            aria-selected={tab === one}
            onClick={() => setTab(one)}
            className={`min-h-10 flex-1 rounded-lg px-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring ${
              tab === one
                ? "bg-primary font-medium text-primary-foreground"
                : "text-muted-foreground"
            }`}
          >
            {one === "results"
              ? t("phone.results", { count: job ? job.ads_found + job.possible_ads_found : 0 })
              : t("phone.channels", { count: channels.length })}
          </button>
        ))}
      </div>
      <div className="flex min-w-0 flex-col gap-4 max-md:contents lg:order-2">
        <AdSearchRun
          initial={search}
          onError={report}
          onJob={follow}
          refresh={changes}
          phone={{
            open: sheet,
            onClose: () => setSheet(false),
            hidden: tab !== "results" && !sheet,
            selected,
            total: channels.length,
            onChannels: () => {
              setSheet(false);
              setTab("channels");
            },
          }}
        />
        {sheet || jobActive ? null : (
          <button
            type="button"
            onClick={() => setSheet(true)}
            className="fixed right-4 bottom-[calc(4.5rem+max(1rem,env(safe-area-inset-bottom)))] z-20 inline-flex h-12 items-center rounded-full bg-primary px-5 text-sm font-semibold text-primary-foreground shadow-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring md:hidden"
          >
            {t("phone.newSearch")}
          </button>
        )}
        <div className={tab === "results" ? "contents" : "contents max-md:hidden"}>
          {job ? (
            <AdSearchResults
              jobId={job.id}
              channels={channels}
              // The list follows the search: every new count asks for it again.
              refreshKey={`${job.status}:${job.ads_found}:${job.possible_ads_found}`}
              onError={report}
              onChanged={() => setChanges((count) => count + 1)}
            />
          ) : null}
        </div>
      </div>

      <div className="flex min-w-0 flex-col gap-4 max-md:contents lg:order-1">
        <div className={`flex gap-2 ${tab === "channels" ? "" : "max-md:hidden"}`}>
          {(["add", "import"] as const).map((one) => (
            <button
              key={one}
              type="button"
              aria-expanded={tool === one}
              onClick={() => setTool(tool === one ? null : one)}
              className={`${buttonClass} min-h-11 flex-1 ${tool === one ? "bg-muted" : "theme bg-background"}`}
            >
              {t(`phone.${one}`)}
            </button>
          ))}
        </div>

        <form
          onSubmit={(event) => void add(event)}
          className={`${card} ${tool !== "add" ? "hidden" : tab === "channels" ? "" : "max-md:hidden"}`}
        >
          <h2 className="text-base font-semibold">{t("addTitle")}</h2>
          <textarea
            name="text"
            rows={3}
            aria-label={t("addLabel")}
            placeholder={t("addPlaceholder")}
            className={`${fieldClass} py-2`}
          />
          <p className="text-xs text-muted-foreground">{t("addHint")}</p>
          <button type="submit" disabled={busy} className={primaryClass}>
            {t(busy ? "adding" : "add")}
          </button>
          {outcome ? (
            <div role="status" className="flex flex-col gap-1 text-sm">
              <p>
                {t("added", { count: outcome.added.length })}
                {outcome.duplicates > 0 ? ` ${t("duplicates", { count: outcome.duplicates })}` : ""}
              </p>
              {outcome.invalid.length > 0 ? (
                <>
                  <p className="text-danger">{t("invalidTitle")}</p>
                  <ul className="list-inside list-disc text-danger">
                    {outcome.invalid.map((one, index) => (
                      <li key={`${one.input}:${index}`} className="break-all">
                        {one.input} —{" "}
                        {t(
                          `invalid.${(INVALID_CODES as readonly string[]).includes(one.code) ? (one.code as InvalidCode) : "invalid_format"}`,
                        )}
                      </li>
                    ))}
                  </ul>
                </>
              ) : null}
            </div>
          ) : null}
        </form>

        <div
          className={
            tool !== "import"
              ? "hidden"
              : tab === "channels"
                ? "contents"
                : "contents max-md:hidden"
          }
        >
          <AdSearchImport onImported={setChannels} />
        </div>

        <section
          className={`${card} ${tab === "channels" ? "" : "max-md:hidden"}`}
          aria-labelledby="ad-channels-title"
        >
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="ad-channels-title" className="text-base font-semibold">
              {t("channels")}
            </h2>
            <span className="text-xs text-muted-foreground">
              {t("channelsCount", { count: channels.length, selected })}
            </span>
          </div>
          {channels.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("empty")}</p>
          ) : (
            <ul className="flex flex-col">
              {channels.map((channel) => (
                <li
                  key={channel.id}
                  className="flex flex-col gap-2 border-t border-border py-3 first:border-t-0 first:pt-0"
                >
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <input
                      type="checkbox"
                      checked={channel.is_selected}
                      disabled={busy}
                      aria-label={t("select", { name: channel.name })}
                      onChange={(event) => {
                        const checked = event.target.checked;
                        void act(() =>
                          callApi<AdChannel>(base(channel.id), {
                            method: "PATCH",
                            body: { is_selected: checked },
                          }),
                        ).then((updated) => updated && replace(updated));
                      }}
                      className="size-5 accent-primary"
                    />
                    <span className="min-w-0 font-medium break-all">{channel.name}</span>
                    {channel.title ? (
                      <span className="min-w-0 text-sm break-words text-muted-foreground">
                        {channel.title}
                      </span>
                    ) : null}
                    <span
                      className="chip"
                      data-tone={channel.access_status === "ok" ? "green" : undefined}
                    >
                      {t(
                        `status.${(STATUSES as readonly string[]).includes(channel.access_status) ? (channel.access_status as Status) : "pending"}`,
                      )}
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      aria-label={t("removeLabel", { name: channel.name })}
                      onClick={() => {
                        if (window.confirm(t("confirmRemove", { name: channel.name }))) {
                          void act(() =>
                            callApi<null>(base(channel.id), { method: "DELETE" }),
                          ).then(
                            (done) =>
                              done !== null &&
                              setChannels((current) =>
                                current.filter((one) => one.id !== channel.id),
                              ),
                          );
                        }
                      }}
                      className={`${buttonClass} ml-auto`}
                    >
                      {t("remove")}
                    </button>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5 pl-8">
                    <span className="text-xs text-muted-foreground">{t("dates")}:</span>
                    {channel.known_dates.length === 0 ? (
                      <span className="text-xs text-muted-foreground">{t("noDates")}</span>
                    ) : (
                      channel.known_dates.map((day) => (
                        <span key={day} className="chip">
                          {showDay(day)}
                          <button
                            type="button"
                            disabled={busy}
                            aria-label={t("removeDate", { date: showDay(day), name: channel.name })}
                            onClick={() =>
                              void act(() =>
                                callApi<AdChannel>(`${base(channel.id)}/dates/${day}`, {
                                  method: "DELETE",
                                }),
                              ).then((updated) => updated && replace(updated))
                            }
                            className="-mr-1 rounded p-0.5 hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring"
                          >
                            <Icon name="close" className="size-3.5" />
                          </button>
                        </span>
                      ))
                    )}
                    <form
                      onSubmit={(event) => void addDate(event, channel)}
                      className="flex items-center gap-1.5"
                    >
                      <input
                        type="date"
                        name="day"
                        max={today}
                        min="2013-08-01"
                        aria-label={t("dateLabel", { name: channel.name })}
                        className={`${fieldClass} h-9`}
                      />
                      <button type="submit" disabled={busy} className={buttonClass}>
                        {t("addDate")}
                      </button>
                    </form>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
      {/* Room for the round button, so that it covers nothing at the end of the list. */}
      <div aria-hidden className="h-14 md:hidden" />
    </div>
  );
}
