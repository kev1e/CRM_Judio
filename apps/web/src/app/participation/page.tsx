import { API_PATHS, type ProjectList } from "@crm/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { ParticipationMap } from "@/components/participation-map";
import { getApiInternalUrl } from "@/lib/env";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

async function fetchProjects(cookieHeader: string): Promise<ProjectList | null> {
  try {
    const response = await fetch(new URL(API_PATHS.projects, getApiInternalUrl()), {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
      headers: { Accept: "application/json", Cookie: cookieHeader },
    });
    return response.ok ? ((await response.json()) as ProjectList) : null;
  } catch {
    return null;
  }
}

export default async function ParticipationPage({
  searchParams,
}: {
  searchParams: Promise<{ project?: string }>;
}) {
  const cookieHeader = (await cookies()).toString();
  const session = await fetchCurrentSession(cookieHeader);
  if (session.state === "anonymous") {
    redirect("/login");
  }
  // The API returns only the projects the viewer may see; the map adds nothing to that.
  const list = session.state === "authenticated" ? await fetchProjects(cookieHeader) : null;
  if (session.state !== "authenticated" || list === null) {
    notFound();
  }
  const { project } = await searchParams;

  return (
    <AppShell me={session.me} active="participation">
      <ParticipationMap
        projects={list.results}
        initialProjectId={project}
        canCreate={list.can_create}
      />
    </AppShell>
  );
}
