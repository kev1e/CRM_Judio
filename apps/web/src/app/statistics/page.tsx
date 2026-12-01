import { API_PATHS, type EmployeeStatisticsList } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AppShell } from "@/components/app-shell";
import { StatisticsPanel } from "@/components/statistics-panel";
import { getApiInternalUrl } from "@/lib/env";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

async function fetchStatistics(cookieHeader: string): Promise<EmployeeStatisticsList | null> {
  try {
    const response = await fetch(new URL(API_PATHS.employeeStatistics, getApiInternalUrl()), {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
      headers: { Accept: "application/json", Cookie: cookieHeader },
    });
    return response.ok ? ((await response.json()) as EmployeeStatisticsList) : null;
  } catch {
    return null;
  }
}

export default async function StatisticsPage() {
  const t = await getTranslations("statistics");
  const cookieHeader = (await cookies()).toString();
  const session = await fetchCurrentSession(cookieHeader);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  // The API returns the viewer's own line and those of the people they may see.
  const list = session.state === "authenticated" ? await fetchStatistics(cookieHeader) : null;
  if (session.state !== "authenticated" || list === null) {
    notFound();
  }

  return (
    <AppShell me={session.me} active="statistics">
      <main className="mx-auto flex max-w-5xl flex-col gap-6 p-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("intro")}</p>
        </div>
        <StatisticsPanel
          rows={list.results}
          countedSince={list.counted_since}
          currentUserId={session.me.user.id}
        />
      </main>
    </AppShell>
  );
}
