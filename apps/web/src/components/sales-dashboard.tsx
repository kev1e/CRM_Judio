"use client";

import { API_PATHS, type SalesDashboard, type SalesSync } from "@crm/contracts";
import { useTranslations } from "next-intl";
import { type ReactNode, useState } from "react";

import { callApi } from "@/lib/api-client";
import {
  changePercent,
  compact,
  copyText,
  money,
  monthAsText,
  monthName,
  monthsAsTable,
  niceMax,
  ringSlices,
  yearOf,
} from "@/lib/sales";

// Chart colours for the CRM's single dark theme: a fixed categorical order for
// the debtors (checked for colour-blind separation), a neutral for "the rest"
// and for the year before.
const SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"];
const NEUTRAL = "#6b7085";
const ACCENT = SERIES[0];

const STATES = ["not_configured", "refused", "unavailable", "format"] as const;
type StateKey = (typeof STATES)[number] | "failed";

const card =
  "theme flex min-w-0 flex-col gap-3 rounded-xl border border-border bg-background p-4 shadow-md";
const copyButton =
  "min-h-9 rounded-lg border border-border px-3 text-xs font-medium whitespace-nowrap hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";
const field =
  "h-10 min-w-44 max-w-64 rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

function Swatch({ color }: { color: string }) {
  return (
    <span
      aria-hidden="true"
      className="inline-block size-2.5 shrink-0 rounded-sm"
      style={{ background: color }}
    />
  );
}

function Tile({ label, value, children }: { label: string; value: string; children?: ReactNode }) {
  return (
    <section className={card}>
      <h2 className="text-sm font-medium text-muted-foreground">{label}</h2>
      <p className="text-3xl font-semibold tracking-tight tabular-nums">{value}</p>
      {children}
    </section>
  );
}

/** The debt as a ring: the largest debtors and "the rest"; the legend carries the numbers. */
function DebtRing({ board }: { board: SalesDashboard }) {
  const t = useTranslations("sales");
  const parts = [
    ...board.debtors.map((one, index) => ({
      key: one.name,
      name: one.name,
      amount: one.amount,
      color: SERIES[index] ?? NEUTRAL,
      note:
        one.oldest === null
          ? null
          : t("oldest", {
              date: new Date(`${one.oldest}T00:00:00Z`).toLocaleDateString("ru-RU", {
                timeZone: "UTC",
              }),
            }),
    })),
    ...(board.debt_other > 0
      ? [{ key: "", name: t("debtOther"), amount: board.debt_other, color: NEUTRAL, note: null }]
      : []),
  ];
  const slices = ringSlices(
    parts.map((part) => part.amount),
    { cx: 90, cy: 90, outer: 84, inner: 52 },
  );
  const [active, setActive] = useState<number | null>(null);

  return (
    <section className={card} aria-labelledby="sales-debt-title">
      <h2 id="sales-debt-title" className="text-base font-semibold">
        {t("debtByBuyer")}
      </h2>
      {parts.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("noDebt")}</p>
      ) : (
        <div className="flex flex-wrap items-center justify-center gap-5">
          <svg
            viewBox="0 0 180 180"
            className="size-44 shrink-0"
            role="img"
            aria-label={t("debtByBuyer")}
          >
            {slices.map((slice, index) =>
              slice === null ? null : (
                <path
                  key={parts[index]?.key}
                  d={slice.path}
                  fillRule="evenodd"
                  fill={parts[index]?.color}
                  // The gap between neighbours is the card's own colour.
                  stroke="var(--background)"
                  strokeWidth={parts.length > 1 ? 2 : 0}
                  opacity={active === null || active === index ? 1 : 0.45}
                  onMouseEnter={() => setActive(index)}
                  onMouseLeave={() => setActive(null)}
                />
              ),
            )}
            <text x="90" y="86" textAnchor="middle" className="fill-muted-foreground text-[10px]">
              {t("debtTotal")}
            </text>
            <text
              x="90"
              y="104"
              textAnchor="middle"
              className="fill-foreground text-[15px] font-semibold"
            >
              {compact(board.debt_total)} ₽
            </text>
          </svg>
          <ul className="flex min-w-0 flex-1 basis-56 flex-col gap-1.5 text-sm">
            {parts.map((part, index) => (
              <li
                key={part.key}
                onMouseEnter={() => setActive(index)}
                onMouseLeave={() => setActive(null)}
                className={`flex items-baseline gap-2 rounded px-1 ${active === index ? "bg-muted" : ""}`}
              >
                <Swatch color={part.color} />
                <span className="min-w-0 flex-1 break-words">
                  {part.name}
                  {part.note ? (
                    <span className="ml-1.5 text-xs text-muted-foreground">{part.note}</span>
                  ) : null}
                </span>
                <span className="tabular-nums">{money(part.amount)}</span>
                <span className="w-10 text-right text-xs text-muted-foreground tabular-nums">
                  {Math.round((slices[index]?.share ?? 0) * 100)}%
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

const PLOT = { width: 720, height: 250, left: 60, right: 8, top: 10, bottom: 38 };

/** Sales of the last 12 months, each beside the same month a year before. */
function MonthlyBars({ board }: { board: SalesDashboard }) {
  const t = useTranslations("sales");
  const [active, setActive] = useState<number | null>(null);
  const months = board.months;
  const top = niceMax(Math.max(0, ...months.flatMap((one) => [one.total, one.last_year])));
  const innerWidth = PLOT.width - PLOT.left - PLOT.right;
  const innerHeight = PLOT.height - PLOT.top - PLOT.bottom;
  const slot = innerWidth / Math.max(months.length, 1);
  const bar = Math.min(18, (slot - 10) / 2);
  const y = (value: number) => PLOT.top + innerHeight - (Math.max(value, 0) / top) * innerHeight;
  const shown = active === null ? null : months[active];
  const change = shown ? changePercent(shown.total, shown.last_year) : null;

  function column(x: number, value: number, color: string) {
    const height = PLOT.top + innerHeight - y(value);
    if (height <= 0) {
      return null;
    }
    const radius = Math.min(4, height, bar / 2);
    // Rounded at the data end, square on the baseline.
    const d = `M ${x} ${y(0)} V ${y(value) + radius} Q ${x} ${y(value)} ${x + radius} ${y(value)} H ${x + bar - radius} Q ${x + bar} ${y(value)} ${x + bar} ${y(value) + radius} V ${y(0)} Z`;
    return <path d={d} fill={color} />;
  }

  return (
    <section className={card} aria-labelledby="sales-monthly-title">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id="sales-monthly-title" className="text-base font-semibold">
          {t("monthly")}
        </h2>
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
          <li className="flex items-center gap-1.5">
            <Swatch color={NEUTRAL} />
            {t("yearBefore")}
          </li>
          <li className="flex items-center gap-1.5">
            <Swatch color={ACCENT ?? NEUTRAL} />
            {t("thisYear")}
          </li>
        </ul>
      </div>
      <p role="status" className="min-h-5 text-sm text-muted-foreground">
        {shown
          ? [
              t("monthlyValue", {
                month: monthName(shown.month),
                total: money(shown.total),
                lastYear: money(shown.last_year),
              }),
              change === null
                ? null
                : t("monthlyChange", { change: `${change > 0 ? "+" : ""}${change}%` }),
            ]
              .filter(Boolean)
              .join(" · ")
          : t("monthlyPick")}
      </p>
      <div className="quiet-scroll overflow-x-auto">
        <svg
          viewBox={`0 0 ${PLOT.width} ${PLOT.height}`}
          className="w-full min-w-[34rem]"
          role="img"
          aria-label={t("monthly")}
          onMouseLeave={() => setActive(null)}
        >
          {[0, 0.25, 0.5, 0.75, 1].map((part) => (
            <g key={part}>
              <line
                x1={PLOT.left}
                x2={PLOT.width - PLOT.right}
                y1={y(top * part)}
                y2={y(top * part)}
                stroke="var(--border)"
                strokeWidth="1"
              />
              <text
                x={PLOT.left - 6}
                y={y(top * part) + 3.5}
                textAnchor="end"
                className="fill-muted-foreground text-[10px] tabular-nums"
              >
                {compact(top * part)}
              </text>
            </g>
          ))}
          {months.map((one, index) => {
            const x = PLOT.left + slot * index;
            const middle = x + slot / 2;
            return (
              <g key={one.month} onMouseEnter={() => setActive(index)}>
                {/* The whole slot answers the pointer, not only the thin bars. */}
                <rect
                  x={x}
                  y={PLOT.top}
                  width={slot}
                  height={innerHeight}
                  fill={active === index ? "var(--muted)" : "transparent"}
                />
                {column(middle - bar - 1, one.last_year, NEUTRAL)}
                {column(middle + 1, one.total, ACCENT ?? NEUTRAL)}
                <text
                  x={middle}
                  y={PLOT.height - 22}
                  textAnchor="middle"
                  className="fill-muted-foreground text-[10px]"
                >
                  {monthName(one.month, "short")}
                </text>
                {index === 0 || one.month.slice(5, 7) === "01" ? (
                  <text
                    x={middle}
                    y={PLOT.height - 8}
                    textAnchor="middle"
                    className="fill-muted-foreground text-[10px]"
                  >
                    {yearOf(one.month)}
                  </text>
                ) : null}
              </g>
            );
          })}
        </svg>
      </div>
    </section>
  );
}

/**
 * The months as a table, newest first, each with a button that copies its
 * figures as text, and one that copies the whole table for a spreadsheet.
 */
function MonthsTable({ board }: { board: SalesDashboard }) {
  const t = useTranslations("sales");
  // What was copied last: a month, "all", or nothing; "failed" when the browser refused.
  const [copied, setCopied] = useState<string | null>(null);
  const months = [...board.months].reverse();
  const labels = {
    month: t("colMonth"),
    total: t("colTotal"),
    paid: t("paid"),
    debt: t("inDebt"),
    count: t("colCount"),
    lastYear: t("colLastYear"),
    channel: t("channel"),
    buyer: t("buyer"),
  };
  const filter = { channel: board.channel, buyer: board.buyer };

  async function copy(key: string, text: string) {
    setCopied((await copyText(text)) ? key : "failed");
  }

  return (
    <section className={card} aria-labelledby="sales-months-title">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="sales-months-title" className="text-base font-semibold">
          {t("byMonth")}
        </h2>
        <button
          type="button"
          onClick={() => void copy("all", monthsAsTable(board.months, labels, filter))}
          className={copyButton}
        >
          {t(copied === "all" ? "copied" : "copyAll")}
        </button>
      </div>
      <p className="text-xs text-muted-foreground">{t("copyHint")}</p>
      {copied === "failed" ? (
        <p role="alert" className="text-sm text-danger">
          {t("copyFailed")}
        </p>
      ) : null}
      {/* `relative`: the hidden heading of the last column stays inside the scrolled box. */}
      <div className="quiet-scroll relative overflow-x-auto">
        <table className="w-full min-w-[56rem] text-left text-sm tabular-nums">
          <thead className="text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="py-1.5 font-medium">
                {labels.month}
              </th>
              <th scope="col" className="py-1.5 pl-6 text-right font-medium whitespace-nowrap">
                {labels.total}
              </th>
              <th scope="col" className="py-1.5 pl-6 text-right font-medium whitespace-nowrap">
                {labels.paid}
              </th>
              <th scope="col" className="py-1.5 pl-6 text-right font-medium whitespace-nowrap">
                {labels.debt}
              </th>
              <th scope="col" className="py-1.5 pl-6 text-right font-medium whitespace-nowrap">
                {labels.count}
              </th>
              <th scope="col" className="py-1.5 pl-6 text-right font-medium whitespace-nowrap">
                {labels.lastYear}
              </th>
              <th scope="col" className="sticky right-0 bg-background py-1.5">
                <span className="sr-only">{t("copy")}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {months.map((one) => (
              <tr key={one.month} className="border-t border-border">
                <th scope="row" className="py-1.5 pr-3 font-normal whitespace-nowrap">
                  {monthName(one.month)}
                </th>
                <td className="py-1.5 pl-6 text-right whitespace-nowrap">{money(one.total)}</td>
                <td className="py-1.5 pl-6 text-right whitespace-nowrap">{money(one.paid)}</td>
                <td className="py-1.5 pl-6 text-right whitespace-nowrap">
                  {one.debt > 0 ? money(one.debt) : "—"}
                </td>
                <td className="py-1.5 pl-6 text-right">{one.count}</td>
                <td className="py-1.5 pl-6 text-right whitespace-nowrap text-muted-foreground">
                  {money(one.last_year)}
                </td>
                {/* Stays in sight while the figures scroll sideways under it. */}
                <td className="sticky right-0 bg-background py-1 pl-4 text-right">
                  <button
                    type="button"
                    aria-label={t("copyMonth", { month: monthName(one.month) })}
                    onClick={() => void copy(one.month, monthAsText(one, labels, filter))}
                    className={copyButton}
                  >
                    {t(copied === one.month ? "copied" : "copy")}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function TopBuyers({ board }: { board: SalesDashboard }) {
  const t = useTranslations("sales");
  const largest = Math.max(1, ...board.top_buyers.map((one) => one.amount));
  return (
    <section className={card} aria-labelledby="sales-buyers-title">
      <h2 id="sales-buyers-title" className="text-base font-semibold">
        {t("topBuyers")}
      </h2>
      {board.top_buyers.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("noSales")}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[34rem] text-left text-sm tabular-nums">
            <thead className="text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="py-1.5 font-medium">
                  {t("colBuyer")}
                </th>
                <th scope="col" className="w-2/5 py-1.5 font-medium">
                  {t("colAmount")}
                </th>
                <th scope="col" className="py-1.5 text-right font-medium">
                  {t("colCount")}
                </th>
                <th scope="col" className="py-1.5 text-right font-medium">
                  {t("colDebt")}
                </th>
              </tr>
            </thead>
            <tbody>
              {board.top_buyers.map((one) => (
                <tr key={one.name} className="border-t border-border">
                  <th scope="row" className="py-1.5 pr-3 font-normal break-words">
                    {one.name}
                  </th>
                  <td className="py-1.5 pr-3">
                    <span className="flex items-center gap-2 whitespace-nowrap">
                      <span
                        aria-hidden="true"
                        className="h-2 rounded-r"
                        style={{
                          width: `${Math.max(1, (Math.max(one.amount, 0) / largest) * 55)}%`,
                          background: ACCENT,
                        }}
                      />
                      {money(one.amount)}
                    </span>
                  </td>
                  <td className="py-1.5 text-right">{one.count}</td>
                  <td className="py-1.5 text-right">{one.debt > 0 ? money(one.debt) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/**
 * «Продажи и долги» (D062): the figures of the company's sales spreadsheet.
 * Read-only — the spreadsheet is the source; the two lists above narrow every
 * block to a channel and/or a buyer.
 */
export function SalesDashboardPanel({ initial }: { initial: SalesDashboard }) {
  const t = useTranslations("sales");
  const [board, setBoard] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function load(channel: string, buyer: string) {
    const query = new URLSearchParams();
    if (channel) {
      query.set("channel", channel);
    }
    if (buyer) {
      query.set("buyer", buyer);
    }
    const tail = query.toString();
    const result = await callApi<SalesDashboard>(
      tail ? `${API_PATHS.salesStats}?${tail}` : API_PATHS.salesStats,
      { method: "GET" },
    );
    setFailed(!result.ok);
    if (result.ok) {
      setBoard(result.data);
    }
  }

  async function refresh() {
    setBusy(true);
    const result = await callApi<SalesSync>(API_PATHS.salesRefresh, { method: "POST" });
    if (result.ok) {
      await load(board.channel, board.buyer);
    } else {
      setFailed(true);
    }
    setBusy(false);
  }

  const sync = board.sync;
  const state: StateKey | null = failed
    ? "failed"
    : !sync.configured
      ? "not_configured"
      : (STATES as readonly string[]).includes(sync.error)
        ? (sync.error as StateKey)
        : sync.error
          ? "unavailable"
          : null;
  const monthChange = changePercent(board.month_total, board.month_last_year);

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-xs text-muted-foreground">
          {t("channel")}
          <select
            value={board.channel}
            onChange={(event) => void load(event.target.value, board.buyer)}
            className={`theme ${field}`}
          >
            <option value="">{t("allChannels")}</option>
            {board.channels.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted-foreground">
          {t("buyer")}
          <select
            value={board.buyer}
            onChange={(event) => void load(board.channel, event.target.value)}
            className={`theme ${field}`}
          >
            <option value="">{t("allBuyers")}</option>
            {board.buyers.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <div className="ml-auto flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
          <span>
            {sync.synced_at
              ? t("syncedAt", {
                  when: new Date(sync.synced_at).toLocaleString("ru-RU", {
                    day: "numeric",
                    month: "long",
                    hour: "2-digit",
                    minute: "2-digit",
                  }),
                })
              : t("neverSynced")}
          </span>
          <button
            type="button"
            disabled={busy}
            onClick={() => void refresh()}
            className="h-10 rounded-lg border border-border bg-muted px-4 text-sm font-medium text-foreground backdrop-blur hover:bg-white/25 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-60"
          >
            {t(busy ? "refreshing" : "refresh")}
          </button>
        </div>
      </div>

      {state ? (
        <p
          role="alert"
          className="theme rounded-lg border border-danger bg-background px-3 py-2 text-sm text-danger"
        >
          {t(`state.${state}`)}
        </p>
      ) : null}
      {sync.skipped > 0 ? (
        <p className="text-xs text-muted-foreground">{t("skipped", { count: sync.skipped })}</p>
      ) : null}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Tile
          label={t("earned", { month: monthName(board.month) })}
          value={money(board.month_total)}
        >
          <dl className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
            <div className="flex gap-1.5">
              <dt className="text-muted-foreground">{t("paid")}</dt>
              <dd className="tabular-nums">{money(board.month_paid)}</dd>
            </div>
            <div className="flex gap-1.5">
              <dt className="text-muted-foreground">{t("inDebt")}</dt>
              <dd className="tabular-nums">{money(board.month_debt)}</dd>
            </div>
          </dl>
          <p className="text-xs text-muted-foreground">
            {t("placements", { count: board.month_count })}
            {" · "}
            {board.month_last_year > 0
              ? t("lastYear", {
                  month: monthName(board.month),
                  amount: money(board.month_last_year),
                }) + (monthChange === null ? "" : ` (${monthChange > 0 ? "+" : ""}${monthChange}%)`)
              : t("noLastYear")}
          </p>
          <p className="text-xs text-muted-foreground">{t("earnedHint")}</p>
        </Tile>
        <Tile label={t("debtTotal")} value={money(board.debt_total)}>
          <p className="text-sm text-muted-foreground">
            {t("debtCount", { count: board.debt_count })}
          </p>
        </Tile>
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <DebtRing board={board} />
        <MonthlyBars board={board} />
      </div>
      <MonthsTable board={board} />
      <TopBuyers board={board} />
      <p className="text-xs text-muted-foreground">{t("expensesLater")}</p>
    </div>
  );
}
