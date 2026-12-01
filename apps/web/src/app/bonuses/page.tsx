import { API_PATHS, type BonusList, type BonusViewerList } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AppShell } from "@/components/app-shell";
import { BonusesPanel } from "@/components/bonuses-panel";
import { getApiInternalUrl } from "@/lib/env";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

async function fetchJson<T>(path: string, cookieHeader: string): Promise<T | null> {
  try {
    const response = await fetch(new URL(path, getApiInternalUrl()), {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
      headers: { Accept: "application/json", Cookie: cookieHeader },
    });
    return response.ok ? ((await response.json()) as T) : null;
  } catch {
    return null;
  }
}

export default async function BonusesPage() {
  const t = await getTranslations("bonuses");
  const cookieHeader = (await cookies()).toString();
  const session = await fetchCurrentSession(cookieHeader);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  // The API returns only the bonuses the viewer may read.
  const list =
    session.state === "authenticated"
      ? await fetchJson<BonusList>(API_PATHS.bonuses, cookieHeader)
      : null;
  if (session.state !== "authenticated" || list === null) {
    notFound();
  }

  // Only the administrator decides which managers read every department.
  const viewers = list.can_configure
    ? await fetchJson<BonusViewerList>(API_PATHS.bonusViewers, cookieHeader)
    : null;

  return (
    <AppShell me={session.me} active="bonuses">
      <main className="mx-auto flex max-w-5xl flex-col gap-6 p-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">
            {t(list.can_award ? "introManager" : "introOwn")}
          </p>
        </div>
        <BonusesPanel initial={list} initialViewers={viewers?.results ?? null} />
      </main>
    </AppShell>
  );
}
