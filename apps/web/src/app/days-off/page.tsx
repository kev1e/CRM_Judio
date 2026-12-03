import { API_PATHS, type DayOffTable } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AppShell } from "@/components/app-shell";
import { DaysOffPanel } from "@/components/days-off-panel";
import { getApiInternalUrl } from "@/lib/env";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

async function fetchTable(month: string | null, cookieHeader: string): Promise<DayOffTable | null> {
  try {
    const url = new URL(API_PATHS.daysOff, getApiInternalUrl());
    if (month !== null) {
      url.searchParams.set("month", month);
    }
    const response = await fetch(url, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
      headers: { Accept: "application/json", Cookie: cookieHeader },
    });
    return response.ok ? ((await response.json()) as DayOffTable) : null;
  } catch {
    return null;
  }
}

export default async function DaysOffPage({
  searchParams,
}: {
  searchParams: Promise<{ month?: string | string[] }>;
}) {
  const t = await getTranslations("daysOff");
  const cookieHeader = (await cookies()).toString();
  const session = await fetchCurrentSession(cookieHeader);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  const { month } = await searchParams;
  const asked = typeof month === "string" && /^\d{4}-\d{2}$/.test(month) ? month : null;
  // The API returns only the people the viewer may see.
  const table = session.state === "authenticated" ? await fetchTable(asked, cookieHeader) : null;
  if (session.state !== "authenticated" || table === null) {
    notFound();
  }

  return (
    <AppShell me={session.me} active="daysOff">
      <main className="flex flex-col gap-6 p-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("intro")}</p>
        </div>
        <DaysOffPanel key={table.month} initial={table} />
      </main>
    </AppShell>
  );
}
