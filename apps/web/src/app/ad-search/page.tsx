import { API_PATHS, type AdChannelList, type AdSearch } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AdSearchPanel } from "@/components/ad-search-panel";
import { AppShell } from "@/components/app-shell";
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

export default async function AdSearchPage() {
  const t = await getTranslations("adSearch");
  const cookieHeader = (await cookies()).toString();
  const [session, list, search] = await Promise.all([
    fetchCurrentSession(cookieHeader),
    fetchJson<AdChannelList>(API_PATHS.adSearchChannels, cookieHeader),
    fetchJson<AdSearch>(API_PATHS.adSearch, cookieHeader),
  ]);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  // The API decides who uses the section; without the right the page does not exist.
  if (session.state !== "authenticated" || list === null || search === null) {
    notFound();
  }

  return (
    <AppShell me={session.me} active="adSearch">
      <main className="mx-auto flex max-w-7xl flex-col gap-5 p-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("intro")}</p>
        </div>
        <AdSearchPanel initial={list.results} search={search} />
      </main>
    </AppShell>
  );
}
