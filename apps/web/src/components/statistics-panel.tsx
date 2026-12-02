"use client";

import type { EmployeeStatistics } from "@crm/contracts";
import { useFormatter, useTranslations } from "next-intl";

import { Duration } from "@/components/duration";
import { Avatar } from "@/components/avatar";

function Tile({ label, value, tone }: { label: string; value: number; tone?: string }) {
  return (
    <div className="flex flex-col rounded-xl bg-surface px-3 py-2">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className={`text-2xl font-semibold tabular-nums ${tone ?? ""}`}>{value}</dd>
    </div>
  );
}

/**
 * Work statistics, a card per person: how many tasks are done and cancelled,
 * how many are on the board now, and how long tasks wait and stay in work.
 * The server decides whose cards the viewer gets.
 */
export function StatisticsPanel({
  rows,
  countedSince,
  currentUserId,
}: {
  rows: EmployeeStatistics[];
  /** When the time counter started; earlier time was not recorded. */
  countedSince: string | null;
  currentUserId: string;
}) {
  const t = useTranslations("statistics");
  const format = useFormatter();
  // The viewer's own card first.
  const ordered = [...rows].sort(
    (a, b) => Number(b.user.id === currentUserId) - Number(a.user.id === currentUserId),
  );

  return (
    <div className="flex flex-col gap-5">
      {ordered.length === 0 ? <p className="text-muted-foreground">{t("empty")}</p> : null}
      <ul className="grid gap-4 lg:grid-cols-2">
        {ordered.map((row) => (
          <li key={row.user.id}>
            <section
              aria-labelledby={`statistics-${row.user.id}`}
              className="flex h-full flex-col gap-3 rounded-2xl border border-border p-4"
            >
              <h2
                id={`statistics-${row.user.id}`}
                className="flex items-center gap-2.5 text-base font-semibold"
              >
                <Avatar name={row.user.name} userId={row.user.id} className="size-8 text-xs" />
                {row.user.name}
                {row.user.id === currentUserId ? (
                  <span className="text-sm font-normal text-muted-foreground">({t("you")})</span>
                ) : null}
              </h2>
              <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <Tile label={t("completed")} value={row.completed} tone="text-success" />
                <Tile label={t("cancelled")} value={row.cancelled} />
                <Tile label={t("waiting")} value={row.waiting} />
                <Tile label={t("inWork")} value={row.in_work} />
              </dl>
              <table className="w-full text-sm">
                <caption className="sr-only">{t("timeCaption", { name: row.user.name })}</caption>
                <thead className="text-left text-xs text-muted-foreground">
                  <tr>
                    <th className="py-1 font-normal">{t("timeOfTasks")}</th>
                    <th className="py-1 font-normal">{t("total")}</th>
                    <th className="py-1 font-normal">{t("average")}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="border-t border-border">
                    <th scope="row" className="py-1.5 text-left font-normal">
                      {t("timeWaiting")}
                    </th>
                    <td className="py-1.5 tabular-nums">
                      <Duration seconds={row.waiting_seconds} />
                    </td>
                    <td className="py-1.5 tabular-nums">
                      {row.average_waiting_seconds === null ? (
                        t("noData")
                      ) : (
                        <Duration seconds={row.average_waiting_seconds} />
                      )}
                    </td>
                  </tr>
                  <tr className="border-t border-border">
                    <th scope="row" className="py-1.5 text-left font-normal">
                      {t("timeInWork")}
                    </th>
                    <td className="py-1.5 tabular-nums">
                      <Duration seconds={row.in_work_seconds} />
                    </td>
                    <td className="py-1.5 tabular-nums">
                      {row.average_in_work_seconds === null ? (
                        t("noData")
                      ) : (
                        <Duration seconds={row.average_in_work_seconds} />
                      )}
                    </td>
                  </tr>
                </tbody>
              </table>
            </section>
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted-foreground">
        {countedSince
          ? t("since", {
              date: format.dateTime(new Date(countedSince), {
                day: "2-digit",
                month: "2-digit",
                year: "numeric",
              }),
            })
          : t("notCountedYet")}{" "}
        {t("hint")}
      </p>
    </div>
  );
}
