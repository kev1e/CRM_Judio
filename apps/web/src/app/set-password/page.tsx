import { EnvironmentBadge } from "@/components/environment-badge";
import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { SetPasswordForm } from "@/components/set-password-form";

// The address carries a one-time secret in its fragment: send no Referer anywhere.
export const metadata: Metadata = { referrer: "no-referrer" };

export default async function SetPasswordPage() {
  const t = await getTranslations("home");

  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-4 py-6">
      <div className="sheet flex flex-col p-6">
        <header className="flex items-center justify-between">
          <span className="text-lg font-semibold">{t("title")}</span>
          <EnvironmentBadge />
        </header>
        <main className="flex flex-col pt-8 pb-2">
          <SetPasswordForm />
        </main>
      </div>
    </div>
  );
}
