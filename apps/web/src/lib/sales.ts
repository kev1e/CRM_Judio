/** Pure helpers of the «Продажи и долги» screen: money, months, chart geometry. */

const MONEY = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 });
const COMPACT = new Intl.NumberFormat("ru-RU", { notation: "compact", maximumFractionDigits: 1 });

export function money(amount: number): string {
  return `${MONEY.format(amount)} ₽`;
}

export function compact(amount: number): string {
  return COMPACT.format(amount);
}

/** "2026-12-01" → a date at UTC midnight, so no time zone moves the month. */
function monthDate(iso: string): Date {
  const [year, month] = iso.split("-").map(Number);
  return new Date(Date.UTC(year ?? 1970, (month ?? 1) - 1, 1));
}

export function monthName(iso: string, form: "long" | "short" = "long"): string {
  const date = monthDate(iso);
  if (form === "short") {
    return new Intl.DateTimeFormat("ru-RU", { month: "short", timeZone: "UTC" })
      .format(date)
      .replace(".", "");
  }
  // "декабрь 2026" — the nominative, without "г.".
  const name = new Intl.DateTimeFormat("ru-RU", { month: "long", timeZone: "UTC" }).format(date);
  return `${name} ${date.getUTCFullYear()}`;
}

export function yearOf(iso: string): number {
  return monthDate(iso).getUTCFullYear();
}

/** The change against a year before, in whole percent; null when there is no base. */
export function changePercent(now: number, before: number): number | null {
  return before > 0 ? Math.round(((now - before) / before) * 100) : null;
}

/** A round top of the value axis, not lower than `value`: 1, 2, 2.5, 5 × 10ⁿ. */
export function niceMax(value: number): number {
  if (value <= 0) {
    return 1;
  }
  const power = 10 ** Math.floor(Math.log10(value));
  for (const step of [1, 2, 2.5, 5, 10]) {
    if (step * power >= value) {
      return step * power;
    }
  }
  return 10 * power;
}

export type Slice = { value: number; share: number; path: string };

/**
 * Ring segments for the values, clockwise from the top. Zero and negative
 * values get no segment. A single value is drawn as two half rings, since an
 * arc cannot start and end at the same point.
 */
export function ringSlices(
  values: number[],
  { cx, cy, outer, inner }: { cx: number; cy: number; outer: number; inner: number },
): (Slice | null)[] {
  const total = values.reduce((sum, value) => sum + Math.max(value, 0), 0);
  let turned = 0;
  const point = (radius: number, turn: number) => {
    const angle = turn * 2 * Math.PI - Math.PI / 2;
    return `${(cx + radius * Math.cos(angle)).toFixed(2)} ${(cy + radius * Math.sin(angle)).toFixed(2)}`;
  };
  const arc = (from: number, to: number) => {
    const large = to - from > 0.5 ? 1 : 0;
    return [
      `M ${point(outer, from)}`,
      `A ${outer} ${outer} 0 ${large} 1 ${point(outer, to)}`,
      `L ${point(inner, to)}`,
      `A ${inner} ${inner} 0 ${large} 0 ${point(inner, from)}`,
      "Z",
    ].join(" ");
  };
  return values.map((value) => {
    if (value <= 0 || total <= 0) {
      return null;
    }
    const share = value / total;
    const from = turned;
    turned += share;
    const path =
      share >= 0.9999 ? `${arc(from, from + 0.5)} ${arc(from + 0.5, from + 1)}` : arc(from, turned);
    return { value, share, path };
  });
}

type MonthFigures = {
  month: string;
  total: number;
  paid: number;
  debt: number;
  count: number;
  last_year: number;
};
type CopyLabels = {
  month: string;
  total: string;
  paid: string;
  debt: string;
  count: string;
  lastYear: string;
  channel: string;
  buyer: string;
};
type CopyFilter = { channel: string; buyer: string };

function filterLines(labels: CopyLabels, filter: CopyFilter): string[] {
  return [
    ...(filter.channel ? [`${labels.channel}: ${filter.channel}`] : []),
    ...(filter.buyer ? [`${labels.buyer}: ${filter.buyer}`] : []),
  ];
}

const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
// A plain space between thousands: it survives any messenger.
const plain = (amount: number) => money(amount).replace(/\s/g, " ");

/** One month as a few lines of text, to paste into a message. */
export function monthAsText(one: MonthFigures, labels: CopyLabels, filter: CopyFilter): string {
  return [
    capital(monthName(one.month)),
    ...filterLines(labels, filter),
    `${labels.total}: ${plain(one.total)}`,
    `${labels.paid}: ${plain(one.paid)}`,
    `${labels.debt}: ${plain(one.debt)}`,
    `${labels.count}: ${one.count}`,
    `${labels.lastYear}: ${plain(one.last_year)}`,
  ].join("\n");
}

/**
 * Every month as tab-separated rows, oldest first, to paste into a
 * spreadsheet: numbers without spaces or a currency sign, so they stay numbers.
 */
export function monthsAsTable(
  months: MonthFigures[],
  labels: CopyLabels,
  filter: CopyFilter,
): string {
  const head = [
    labels.month,
    labels.total,
    labels.paid,
    labels.debt,
    labels.count,
    labels.lastYear,
  ];
  const rows = months.map((one) => [
    capital(monthName(one.month)),
    one.total,
    one.paid,
    one.debt,
    one.count,
    one.last_year,
  ]);
  return [
    ...filterLines(labels, filter),
    head.join("\t"),
    ...rows.map((row) => row.join("\t")),
  ].join("\n");
}

/** Puts text on the clipboard; false when the browser does not allow it. */
export async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fall through to the older way below.
  }
  try {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const done = document.execCommand("copy");
    area.remove();
    return done;
  } catch {
    return false;
  }
}
