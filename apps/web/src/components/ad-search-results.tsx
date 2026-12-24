"use client";

import {
  API_PATHS,
  type AdChannel,
  type AdDateOutcome,
  type AdDateOutcomeList,
  type AdResult,
  type AdResultDetail,
  type AdResultList,
} from "@crm/contracts";
import { useFormatter, useTranslations } from "next-intl";
import { useCallback, useEffect, useState } from "react";

import { callApi } from "@/lib/api-client";

const TABS = ["ads", "possible", "native", "all"] as const;
type Tab = (typeof TABS)[number];
const SORTS = ["published_at", "ad_score", "views", "channel"] as const;
type Sort = (typeof SORTS)[number];
const OUTCOMES = ["not_found", "not_checked", "check_error", "access_error"] as const;
type Outcome = (typeof OUTCOMES)[number];
const PAGE = 30;

const card = "theme flex min-w-0 flex-col gap-3 rounded-xl border border-border bg-background p-4";
const fieldClass =
  "h-10 rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const buttonClass =
  "inline-flex min-h-9 items-center justify-center rounded-lg border border-border px-3 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60";

/** Only a link the CRM itself built to a post is opened: https://t.me/<channel>/<number>. */
function safePostUrl(url: string): string | null {
  return /^https:\/\/t\.me\/(?:c\/\d+|[A-Za-z][A-Za-z0-9_]{3,31})\/\d+$/.test(url) ? url : null;
}

/**
 * What the search found (D069): the publications that still existed when they
 * were checked, with filters, a person's own verdict, and the known days for
 * which nothing was found.
 */
export function AdSearchResults({
  jobId,
  channels,
  refreshKey,
  onError,
  onChanged,
}: {
  /** Called after a person's verdict changed the numbers of the search. */
  onChanged?: () => void;
  jobId: string;
  channels: AdChannel[];
  /** Changes when the search moved on: the list is read again. */
  refreshKey: string;
  onError: (code: string | null) => void;
}) {
  const t = useTranslations("adSearch.results");
  const format = useFormatter();
  const [tab, setTab] = useState<Tab>("ads");
  const [query, setQuery] = useState("");
  const [channelId, setChannelId] = useState("");
  const [sort, setSort] = useState<Sort>("published_at");
  const [rejected, setRejected] = useState(false);
  const [limit, setLimit] = useState(PAGE);
  const [page, setPage] = useState<AdResultList | null>(null);
  const [opened, setOpened] = useState<AdResultDetail | null>(null);
  const [days, setDays] = useState<AdDateOutcome[]>([]);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const params = new URLSearchParams({ tab, sort, order: "desc", limit: String(limit) });
    if (query.trim()) {
      params.set("q", query.trim());
    }
    if (channelId) {
      params.set("channel_id", channelId);
    }
    if (rejected) {
      params.set("include_rejected", "true");
    }
    const base = `${API_PATHS.adSearch}/${jobId}`;
    const [list, outcomes] = await Promise.all([
      callApi<AdResultList>(`${base}/results?${params.toString()}`, { method: "GET" }),
      callApi<AdDateOutcomeList>(`${base}/date-outcomes?status=${OUTCOMES.join(",")}`, {
        method: "GET",
      }),
    ]);
    if (list.ok) {
      setPage(list.data);
    }
    if (outcomes.ok) {
      setDays(outcomes.data.results);
    }
  }, [jobId, tab, query, channelId, sort, rejected, limit]);

  useEffect(() => {
    // A short pause, so that typing in the search box asks the server once.
    const timer = window.setTimeout(() => void load(), 250);
    return () => window.clearTimeout(timer);
  }, [load, refreshKey]);

  async function open(result: AdResult) {
    if (opened?.id === result.id) {
      setOpened(null);
      return;
    }
    const found = await callApi<AdResultDetail>(`${API_PATHS.adSearchResults}/${result.id}`, {
      method: "GET",
    });
    if (found.ok) {
      setOpened(found.data);
    } else {
      onError(found.code);
    }
  }

  async function classify(result: AdResult, verdict: "manual_ad" | "manual_rejected" | null) {
    setBusy(true);
    onError(null);
    const saved = await callApi<AdResultDetail>(`${API_PATHS.adSearchResults}/${result.id}`, {
      method: "PATCH",
      body: { manual_classification: verdict },
    });
    setBusy(false);
    if (!saved.ok) {
      onError(saved.code);
      return;
    }
    if (opened?.id === result.id) {
      setOpened(saved.data);
    }
    onChanged?.();
    await load();
  }

  const counts = {
    ads: page?.ads ?? 0,
    possible: page?.possible ?? 0,
    native: page?.native ?? 0,
  };
  const total = page?.total ?? 0;

  return (
    <>
      <section className={card} aria-labelledby="ad-results-title">
        <h2 id="ad-results-title" className="text-base font-semibold">
          {t("title")}
        </h2>
        <div role="tablist" aria-label={t("title")} className="flex flex-wrap gap-1.5">
          {TABS.map((one) => (
            <button
              key={one}
              type="button"
              role="tab"
              aria-selected={tab === one}
              onClick={() => {
                setTab(one);
                setLimit(PAGE);
              }}
              className={`${buttonClass} ${tab === one ? "border-primary bg-muted font-medium" : ""}`}
            >
              {t(`tabs.${one}`, {
                count: one === "all" ? counts.ads + counts.possible : counts[one],
              })}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-xs text-muted-foreground">
            {t("search")}
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className={`${fieldClass} w-56`}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted-foreground">
            {t("channel")}
            <select
              value={channelId}
              onChange={(event) => setChannelId(event.target.value)}
              className={`${fieldClass} max-w-56`}
            >
              <option value="">{t("allChannels")}</option>
              {channels.map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted-foreground">
            {t("sort")}
            <select
              value={sort}
              onChange={(event) =>
                setSort(SORTS.find((one) => one === event.target.value) ?? "published_at")
              }
              className={fieldClass}
            >
              {SORTS.map((one) => (
                <option key={one} value={one}>
                  {t(`sorts.${one}`)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex h-10 items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={rejected}
              onChange={(event) => setRejected(event.target.checked)}
              className="size-5 accent-primary"
            />
            {t("showRejected", { count: page?.rejected ?? 0 })}
          </label>
        </div>

        {page === null ? (
          <p className="text-sm text-muted-foreground">{t("loading")}</p>
        ) : page.results.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("empty")}</p>
        ) : (
          <ul className="flex flex-col">
            {page.results.map((result) => {
              const url = safePostUrl(result.post_url);
              const detail = opened?.id === result.id ? opened : null;
              return (
                <li
                  key={result.id}
                  className="flex flex-col gap-2 border-t border-border py-3 first:border-t-0"
                >
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
                    <span className="font-medium break-all">{result.channel}</span>
                    <span className="text-muted-foreground">
                      {format.dateTime(new Date(result.published_at), {
                        dateStyle: "short",
                        timeStyle: "short",
                      })}
                    </span>
                    <span
                      className="chip"
                      data-tone={
                        result.manual_classification === "manual_rejected"
                          ? "red"
                          : result.manual_classification === "manual_ad" ||
                              result.automatic_classification === "ad"
                            ? "green"
                            : "orange"
                      }
                    >
                      {result.manual_classification === "manual_ad"
                        ? t("verdict.manual_ad")
                        : result.manual_classification === "manual_rejected"
                          ? t("verdict.manual_rejected")
                          : result.automatic_classification === "ad"
                            ? t("verdict.ad")
                            : t("verdict.possible_ad")}
                    </span>
                    {result.ai_verdict === "native" ? (
                      <span className="chip" data-tone="orange">
                        {t("ai.native")}
                      </span>
                    ) : null}
                    <span className="text-xs text-muted-foreground tabular-nums">
                      {t("score", { score: result.ad_score })}
                    </span>
                    {result.views !== null ? (
                      <span className="text-xs text-muted-foreground tabular-nums">
                        {t("views", { count: result.views })}
                      </span>
                    ) : null}
                  </div>
                  <p className="text-sm break-words">{result.short_description}</p>
                  {result.ai_verdict ? (
                    // The model's words are shown as text, like the post itself.
                    <p className="text-xs break-words text-muted-foreground">
                      {t("ai.says", { confidence: result.ai_confidence ?? 0 })}
                      {result.ai_reason ? ` ${result.ai_reason}` : ""}
                      {result.ai_advertiser
                        ? ` ${t("ai.advertiser", { name: result.ai_advertiser })}`
                        : ""}
                    </p>
                  ) : null}
                  {result.known_dates.length > 0 ? (
                    <p className="text-xs text-muted-foreground">
                      {t("knownDates")}:{" "}
                      {result.known_dates
                        .map((one) =>
                          format.dateTime(new Date(`${one.day}T00:00:00Z`), {
                            dateStyle: "short",
                            timeZone: "UTC",
                          }),
                        )
                        .join(", ")}
                    </p>
                  ) : null}
                  {result.manual_by ? (
                    <p className="text-xs text-muted-foreground">
                      {t("decidedBy", { name: result.manual_by })}
                    </p>
                  ) : null}
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      aria-expanded={detail !== null}
                      onClick={() => void open(result)}
                      className={buttonClass}
                    >
                      {t(detail ? "hide" : "details")}
                    </button>
                    {url ? (
                      <a
                        href={url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className={buttonClass}
                      >
                        {t("openInTelegram")}
                      </a>
                    ) : null}
                    {result.manual_classification === "manual_ad" ? null : (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void classify(result, "manual_ad")}
                        className={buttonClass}
                      >
                        {t("confirm")}
                      </button>
                    )}
                    {result.manual_classification === "manual_rejected" ? null : (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void classify(result, "manual_rejected")}
                        className={buttonClass}
                      >
                        {t("reject")}
                      </button>
                    )}
                    {result.manual_classification ? (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void classify(result, null)}
                        className={buttonClass}
                      >
                        {t("undo")}
                      </button>
                    ) : null}
                  </div>
                  {detail ? (
                    <div className="flex flex-col gap-2 rounded-lg border border-border p-3 text-sm">
                      {/* Shown as plain text: nothing from a channel is ever rendered as markup. */}
                      <p className="break-words whitespace-pre-wrap">
                        {detail.text || t("noText")}
                      </p>
                      {detail.signals.length > 0 ? (
                        <div>
                          <p className="text-xs text-muted-foreground">{t("signals")}</p>
                          <ul className="list-inside list-disc text-xs">
                            {detail.signals.map((signal) => (
                              <li key={signal.code} className="break-words">
                                {signal.title}
                                {signal.weight !== 0
                                  ? ` (${signal.weight > 0 ? "+" : ""}${signal.weight})`
                                  : ""}
                                {signal.evidence ? ` — ${signal.evidence}` : ""}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
        {page !== null && page.results.length < total ? (
          <button
            type="button"
            onClick={() => setLimit((now) => now + PAGE)}
            className={buttonClass}
          >
            {t("more", { shown: page.results.length, total })}
          </button>
        ) : null}
      </section>

      {days.length > 0 ? (
        <section className={card} aria-labelledby="ad-days-title">
          <h2 id="ad-days-title" className="text-base font-semibold">
            {t("daysTitle")}
          </h2>
          <p className="text-xs text-muted-foreground">{t("daysHint")}</p>
          <ul className="flex flex-col gap-1 text-sm">
            {days.map((one) => (
              <li key={one.id} className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
                <span className="tabular-nums">
                  {format.dateTime(new Date(`${one.day}T00:00:00Z`), {
                    dateStyle: "short",
                    timeZone: "UTC",
                  })}
                </span>
                <span className="break-all">{one.channel}</span>
                <span
                  className="chip"
                  data-tone={one.status === "not_found" ? undefined : "orange"}
                >
                  {t(
                    `outcome.${OUTCOMES.find((status) => status === one.status) ?? ("not_checked" as Outcome)}`,
                  )}
                </span>
                {one.status === "not_found" ? (
                  <span className="text-xs text-muted-foreground">
                    {t("postsSeen", { count: one.messages_checked })}
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </>
  );
}
