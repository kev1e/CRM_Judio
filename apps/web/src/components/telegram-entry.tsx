"use client";

import { API_PATHS } from "@crm/contracts";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

import { callApi } from "@/lib/api-client";
import { announceReady, launchData, safeTarget } from "@/lib/telegram-app";

const FAILURES = ["telegram_not_bound", "invalid_init_data", "throttled", "unavailable"] as const;
type Failure = (typeof FAILURES)[number];

/**
 * The door of the Telegram Mini App (D063): signs the person in with the launch
 * data Telegram gave the page and goes on to the page asked for. Opened outside
 * Telegram it simply goes on — the usual sign-in takes over.
 */
export function TelegramEntry({ to }: { to: string | null }) {
  const t = useTranslations("telegramApp");
  const [failure, setFailure] = useState<Failure | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) {
      return;
    }
    started.current = true;
    announceReady();
    const target = safeTarget(to);
    const data = launchData(window.location.hash);
    // The launch data is a credential for a few minutes: it does not stay in
    // the address or in the history.
    window.history?.replaceState?.(null, "", window.location.pathname + window.location.search);
    if (data === null) {
      window.location.replace(target);
      return;
    }
    void callApi(API_PATHS.telegramApp, { method: "POST", body: { init_data: data } }).then(
      (result) => {
        if (result.ok) {
          // A full load: the server pages must see the new session cookie.
          window.location.replace(target);
        } else {
          setFailure(
            (FAILURES as readonly string[]).includes(result.code)
              ? (result.code as Failure)
              : "unavailable",
          );
        }
      },
    );
  }, [to]);

  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-4 py-6">
      <main className="sheet flex flex-col gap-3 p-6">
        <h1 className="text-lg font-semibold">{t("title")}</h1>
        {failure ? (
          <>
            <p role="alert" className="text-sm text-danger">
              {t(`errors.${failure}`)}
            </p>
            {failure === "telegram_not_bound" ? null : (
              <a
                href="/login"
                className="w-fit text-sm font-medium text-primary underline-offset-4 hover:underline"
              >
                {t("usePassword")}
              </a>
            )}
          </>
        ) : (
          <p role="status" className="text-sm text-muted-foreground">
            {t("entering")}
          </p>
        )}
      </main>
    </div>
  );
}
