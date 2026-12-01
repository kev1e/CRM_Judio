import { EnvironmentBadge } from "@/components/environment-badge";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { LoginForm } from "@/components/login-form";
import { fetchCurrentSession } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function LoginPage() {
  const t = await getTranslations("home");
  const session = await fetchCurrentSession((await cookies()).toString());
  if (session.state === "authenticated") {
    redirect("/");
  }

  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-4 py-6">
      <div className="sheet flex flex-col p-6">
        <header className="flex items-center justify-between">
          <span className="text-lg font-semibold">{t("title")}</span>
          <EnvironmentBadge />
        </header>
        <main className="flex flex-col pt-8 pb-2">
          <LoginForm />
        </main>
      </div>
    </div>
  );
}
