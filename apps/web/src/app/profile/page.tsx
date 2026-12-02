import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { AppShell } from "@/components/app-shell";
import { ProfilePanel } from "@/components/profile-panel";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function ProfilePage() {
  const t = await getTranslations("profile");
  const session = await fetchCurrentSession((await cookies()).toString());
  if (session.state === "anonymous") {
    redirect("/login");
  }
  if (session.state !== "authenticated") {
    notFound();
  }

  return (
    <AppShell me={session.me} active="profile">
      <main className="mx-auto flex max-w-3xl flex-col gap-6 p-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("intro")}</p>
        </div>
        <ProfilePanel initial={session.me.user} />
      </main>
    </AppShell>
  );
}
