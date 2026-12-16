import { API_PATHS, type AdChannelList } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AdSearchPanel } from "@/components/ad-search-panel";
import { AppShell } from "@/components/app-shell";
import { getApiInternalUrl } from "@/lib/env";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

async function fetchChannels(cookieHeader: string): Promise<AdChannelList | null> {
  try {
    const response = await fetch(new URL(API_PATHS.adSearchChannels, getApiInternalUrl()), {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
      headers: { Accept: "application/json", Cookie: cookieHeader },
    });
    return response.ok ? ((await response.json()) as AdChannelList) : null;
  } catch {
    return null;
  }
}

export default async function AdSearchPage() {
  const t = await getTranslations("adSearch");
  const cookieHeader = (await cookies()).toString();
  const [session, list] = await Promise.all([
    fetchCurrentSession(cookieHeader),
    fetchChannels(cookieHeader),
  ]);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  // The API decides who uses the section; without the right the page does not exist.
  if (session.state !== "authenticated" || list === null) {
    notFound();
  }

  return (
    <AppShell me={session.me} active="adSearch">
      <main className="mx-auto flex max-w-5xl flex-col gap-5 p-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("intro")}</p>
        </div>
        <AdSearchPanel initial={list.results} />
      </main>
    </AppShell>
  );
}
