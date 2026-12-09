import { API_PATHS, type SheetList } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AppShell } from "@/components/app-shell";
import { SheetsPanel } from "@/components/sheets-panel";
import { getApiInternalUrl } from "@/lib/env";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

async function fetchSheets(cookieHeader: string): Promise<SheetList | null> {
  try {
    const response = await fetch(new URL(API_PATHS.sheets, getApiInternalUrl()), {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
      headers: { Accept: "application/json", Cookie: cookieHeader },
    });
    return response.ok ? ((await response.json()) as SheetList) : null;
  } catch {
    return null;
  }
}

export default async function SheetsPage() {
  const t = await getTranslations("sheets");
  const cookieHeader = (await cookies()).toString();
  const session = await fetchCurrentSession(cookieHeader);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  // The API decides who reads the section; without the right the page does not exist.
  const list = session.state === "authenticated" ? await fetchSheets(cookieHeader) : null;
  if (session.state !== "authenticated" || list === null) {
    notFound();
  }

  return (
    <AppShell me={session.me} active="sheets">
      <main className="mx-auto flex max-w-4xl flex-col gap-6 p-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("intro")}</p>
        </div>
        <SheetsPanel initial={list} />
      </main>
    </AppShell>
  );
}
