"use client";

import { useTranslations } from "next-intl";

import { durationParts } from "@/lib/duration";

/** A length of time in words: "3 д 7 ч", "5 ч 10 мин", "12 мин". */
export function Duration({ seconds }: { seconds: number }) {
  const t = useTranslations("duration");
  const parts = durationParts(seconds);
  switch (parts.unit) {
    case "none":
      return <>{t("none")}</>;
    case "minutes":
      return <>{t("minutes", { minutes: parts.minutes })}</>;
    case "hours":
      return <>{t("hours", { hours: parts.hours, minutes: parts.minutes })}</>;
    case "days":
      return <>{t("days", { days: parts.days, hours: parts.hours })}</>;
  }
}
