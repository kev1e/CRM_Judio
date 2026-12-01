import { API_PATHS, type Structure, type UserList } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AppShell } from "@/components/app-shell";
import { StructureTree } from "@/components/structure-tree";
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

export default async function StructurePage() {
  const t = await getTranslations("structure");
  const cookieHeader = (await cookies()).toString();
  const session = await fetchCurrentSession(cookieHeader);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  // Every employee sees the whole structure (D044); the API still decides.
  const structure =
    session.state === "authenticated"
      ? await fetchJson<Structure>(API_PATHS.structure, cookieHeader)
      : null;
  if (session.state !== "authenticated" || structure === null) {
    notFound();
  }
  const { permissions } = session.me;
  const canManage = permissions["department.manage"] === "company";
  // Whoever changes the links needs every account to choose from.
  const users =
    canManage && permissions["user.read"] === "company"
      ? await fetchJson<UserList>(API_PATHS.users, cookieHeader)
      : null;

  return (
    <AppShell me={session.me} active="structure">
      <main className="flex flex-col gap-6 p-4">
        <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
        <StructureTree
          initialDepartments={structure.departments}
          users={users?.results ?? null}
          initialUnplaced={structure.unplaced}
          canEdit={permissions["user.update"] === "company"}
          canManage={canManage}
          initialHead={structure.head}
        />
      </main>
    </AppShell>
  );
}
