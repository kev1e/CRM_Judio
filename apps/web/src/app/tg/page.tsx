import { TelegramEntry } from "@/components/telegram-entry";

export const dynamic = "force-dynamic";

/** The address the bot opens as a Mini App: `/tg` or `/tg?to=/a-page-of-the-crm`. */
export default async function TelegramAppPage({
  searchParams,
}: {
  searchParams: Promise<{ to?: string | string[] }>;
}) {
  const { to } = await searchParams;
  return <TelegramEntry to={typeof to === "string" ? to : null} />;
}
