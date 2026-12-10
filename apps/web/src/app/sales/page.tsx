import { API_PATHS, type SalesDashboard } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AppShell } from "@/components/app-shell";
import { SalesDashboardPanel } from "@/components/sales-dashboard";
import { getApiInternalUrl } from "@/lib/env";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

async function fetchDashboard(cookieHeader: string): Promise<SalesDashboard | null> {
  try {
    const response = await fetch(new URL(API_PATHS.salesStats, getApiInternalUrl()), {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
      headers: { Accept: "application/json", Cookie: cookieHeader },
    });
    return response.ok ? ((await response.json()) as SalesDashboard) : null;
  } catch {
    return null;
  }
}

export default async function SalesPage() {
  const t = await getTranslations("sales");
  const cookieHeader = (await cookies()).toString();
  const session = await fetchCurrentSession(cookieHeader);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  // The API decides who sees the figures; without the right the page does not exist.
  const board = session.state === "authenticated" ? await fetchDashboard(cookieHeader) : null;
  if (session.state !== "authenticated" || board === null) {
    notFound();
  }

  return (
    <AppShell me={session.me} active="sales">
      <main className="mx-auto flex max-w-6xl flex-col gap-5 p-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("intro")}</p>
        </div>
        <SalesDashboardPanel initial={board} />
      </main>
    </AppShell>
  );
}
