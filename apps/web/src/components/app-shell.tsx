import { API_PATHS, type AvatarList, type Me } from "@crm/contracts";
import { cookies } from "next/headers";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { cache, type ReactNode } from "react";

import { EnvironmentBadge } from "@/components/environment-badge";
import { Avatar, AvatarsProvider, type AvatarVersions } from "@/components/avatar";
import { Icon } from "@/components/icons";
import { LogoutButton } from "@/components/logout-button";
import { MobileNav, type MobileNavItem } from "@/components/mobile-nav";
import { NavPending } from "@/components/nav-pending";
import { RefreshOnChange } from "@/components/refresh-on-change";
import { getApiInternalUrl } from "@/lib/env";

export type NavKey =
  | "mine"
  | "set"
  | "all"
  | "archive"
  | "trash"
  | "projects"
  | "participation"
  | "statistics"
  | "bonuses"
  | "daysOff"
  | "sheets"
  | "sales"
  | "adSearch"
  | "users"
  | "departments"
  | "structure"
  | "workflow"
  | "templates"
  | "profile";

const linkClass =
  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm whitespace-nowrap hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

// D064: on a phone these sections, in this order, make the bar at the bottom —
// the first four the person has; everything else is behind «Ещё».
const MOBILE_FIRST: readonly NavKey[] = ["mine", "all", "projects", "daysOff", "set", "archive"];
const MOBILE_TABS = 4;

// Screens whose content lies directly on the scene; the rest sit on a sheet.
const ON_SCENE: readonly NavKey[] = ["mine", "set", "all", "archive", "trash"];

/** Who has a picture. Without an answer everybody simply gets initials. */
const fetchAvatars = cache(async function fetchAvatars(): Promise<AvatarVersions> {
  try {
    const response = await fetch(new URL(API_PATHS.avatars, getApiInternalUrl()), {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
      headers: { Accept: "application/json", Cookie: (await cookies()).toString() },
    });
    if (!response.ok) {
      return {};
    }
    const list = (await response.json()) as AvatarList;
    return Object.fromEntries(list.results.map((entry) => [entry.id, entry.version]));
  } catch {
    return {};
  }
});

/** Start reading the pictures early, beside the page's own data; the frame reuses the answer. */
export function preloadAvatars(): void {
  void fetchAvatars();
}

/**
 * The frame of every signed-in screen: sections on the left (on a phone, a bar
 * at the bottom with the main ones and «Ещё», D064), the page on the right. A section is listed only if the
 * API says the viewer may use it; the API enforces that again on every request.
 */
export async function AppShell({
  me,
  active,
  children,
}: {
  me: Me;
  active: NavKey;
  children: ReactNode;
}) {
  const t = await getTranslations("nav");
  const avatars = await fetchAvatars();
  const { permissions } = me;
  // The profile is opened from the name at the top, not from this list.
  const items: { key: Exclude<NavKey, "profile">; href: string; show: boolean }[] = [
    { key: "mine", href: "/", show: true },
    // D051: tasks the viewer set to others, to follow them.
    { key: "set", href: "/?view=set", show: Boolean(permissions["task.create"]) },
    { key: "all", href: "/?view=all", show: permissions["task.read"] !== "own" },
    { key: "archive", href: "/?view=archive", show: true },
    { key: "trash", href: "/?view=trash", show: Boolean(permissions["task.delete"]) },
    { key: "projects", href: "/projects", show: true },
    { key: "participation", href: "/participation", show: true },
    { key: "statistics", href: "/statistics", show: true },
    { key: "bonuses", href: "/bonuses", show: Boolean(permissions["bonus.read"]) },
    { key: "daysOff", href: "/days-off", show: Boolean(permissions["dayoff.read"]) },
    { key: "sheets", href: "/sheets", show: Boolean(permissions["sheet.read"]) },
    { key: "sales", href: "/sales", show: Boolean(permissions["sales.read"]) },
    { key: "adSearch", href: "/ad-search", show: Boolean(permissions["adsearch.use"]) },
    { key: "users", href: "/users", show: Boolean(permissions["user.read"]) },
    { key: "departments", href: "/departments", show: Boolean(permissions["department.read"]) },
    { key: "structure", href: "/structure", show: Boolean(permissions["structure.read"]) },
    { key: "workflow", href: "/statuses", show: Boolean(permissions["workflow.manage"]) },
    { key: "templates", href: "/templates", show: Boolean(permissions["template.manage"]) },
  ];

  const shown: MobileNavItem[] = items
    .filter((item) => item.show)
    .map((item) => ({ key: item.key, href: item.href, label: t(item.key) }));
  const primary = MOBILE_FIRST.flatMap((key) => shown.filter((item) => item.key === key)).slice(
    0,
    MOBILE_TABS,
  );
  const rest = shown.filter((item) => !primary.includes(item));

  return (
    <AvatarsProvider versions={avatars}>
      <RefreshOnChange />
      <div className="flex min-h-dvh flex-col pb-[calc(3.75rem+max(1rem,env(safe-area-inset-bottom)))] md:flex-row md:pb-0">
        {/* From the tablet width up: the list on the left. On a phone: the bar below. */}
        <aside className="sidebar hidden shrink-0 flex-col gap-3 p-3 md:sticky md:top-0 md:flex md:h-dvh md:w-60">
          <div className="flex items-center justify-between gap-2 px-1 py-1">
            <a
              href="/profile"
              title={t("profile")}
              aria-current={active === "profile" ? "page" : undefined}
              className="flex min-w-0 flex-1 items-center gap-2.5 rounded-lg px-1 py-1 hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <Avatar name={me.user.display_name} userId={me.user.id} className="size-9 text-xs" />
              <span className="truncate text-sm font-semibold">{me.user.display_name}</span>
            </a>
          </div>
          <EnvironmentBadge />
          <nav aria-label={t("label")} className="overflow-x-auto md:overflow-y-auto">
            <ul className="flex gap-1 md:flex-col">
              {items
                .filter((item) => item.show)
                .map((item) => (
                  <li key={item.key}>
                    {/* Only the screen is fetched, not the whole page (D065); the
                        server still reads the session and the data anew. */}
                    <Link
                      href={item.href}
                      // Nothing is fetched until the link is pressed: a screen
                      // read in advance could be shown stale.
                      prefetch={false}
                      aria-current={item.key === active ? "page" : undefined}
                      className={`${linkClass} ${item.key === active ? "bg-muted font-medium" : ""}`}
                    >
                      <Icon name={item.key} className="size-[18px]" />
                      <span className="flex-1">{t(item.key)}</span>
                      <NavPending />
                    </Link>
                  </li>
                ))}
            </ul>
          </nav>
          <div className="md:mt-auto">
            <LogoutButton />
          </div>
        </aside>
        {ON_SCENE.includes(active) ? (
          <div className="on-scene min-w-0 flex-1">{children}</div>
        ) : (
          <div className="min-w-0 flex-1 p-2 md:p-4">
            <div className="sheet min-h-full overflow-hidden">{children}</div>
          </div>
        )}
        <MobileNav
          label={t("label")}
          moreLabel={t("more")}
          closeLabel={t("closeMore")}
          primary={primary}
          rest={rest}
          active={active}
          profile={
            <a
              href="/profile"
              aria-current={active === "profile" ? "page" : undefined}
              className="flex min-h-12 items-center gap-2.5 rounded-lg px-1 hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <Avatar name={me.user.display_name} userId={me.user.id} className="size-9 text-xs" />
              <span className="min-w-0 flex-1 truncate text-sm font-semibold">
                {me.user.display_name}
              </span>
              <span className="text-xs text-muted-foreground">{t("profile")}</span>
            </a>
          }
        >
          <LogoutButton />
        </MobileNav>
      </div>
    </AvatarsProvider>
  );
}
