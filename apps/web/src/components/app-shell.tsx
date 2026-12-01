import type { Me } from "@crm/contracts";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";

import { EnvironmentBadge } from "@/components/environment-badge";
import { Avatar, Icon } from "@/components/icons";
import { LogoutButton } from "@/components/logout-button";

export type NavKey =
  | "mine"
  | "all"
  | "archive"
  | "trash"
  | "projects"
  | "participation"
  | "statistics"
  | "bonuses"
  | "users"
  | "departments"
  | "structure"
  | "workflow"
  | "templates";

const linkClass =
  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm whitespace-nowrap hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

// Screens whose content lies directly on the scene; the rest sit on a sheet.
const ON_SCENE: readonly NavKey[] = ["mine", "all", "archive", "trash"];

/**
 * The frame of every signed-in screen: sections on the left (on a phone, a
 * scrollable row on top), the page on the right. A section is listed only if the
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
  const { permissions } = me;
  const items: { key: NavKey; href: string; show: boolean }[] = [
    { key: "mine", href: "/", show: true },
    { key: "all", href: "/?view=all", show: permissions["task.read"] !== "own" },
    { key: "archive", href: "/?view=archive", show: true },
    { key: "trash", href: "/?view=trash", show: Boolean(permissions["task.delete"]) },
    { key: "projects", href: "/projects", show: true },
    { key: "participation", href: "/participation", show: true },
    { key: "statistics", href: "/statistics", show: true },
    { key: "bonuses", href: "/bonuses", show: Boolean(permissions["bonus.read"]) },
    { key: "users", href: "/users", show: Boolean(permissions["user.read"]) },
    { key: "departments", href: "/departments", show: Boolean(permissions["department.read"]) },
    { key: "structure", href: "/structure", show: Boolean(permissions["structure.read"]) },
    { key: "workflow", href: "/statuses", show: Boolean(permissions["workflow.manage"]) },
    { key: "templates", href: "/templates", show: Boolean(permissions["template.manage"]) },
  ];

  return (
    <div className="flex min-h-dvh flex-col md:flex-row">
      <aside className="sidebar flex shrink-0 flex-col gap-3 p-3 md:sticky md:top-0 md:h-dvh md:w-60">
        <div className="flex items-center justify-between gap-2 px-1 py-1">
          <span className="flex min-w-0 items-center gap-2.5" title={me.user.crm_login}>
            <Avatar name={me.user.display_name} className="size-9 text-xs" />
            <span className="truncate text-sm font-semibold">{me.user.display_name}</span>
          </span>
        </div>
        <EnvironmentBadge />
        <nav aria-label={t("label")} className="overflow-x-auto md:overflow-y-auto">
          <ul className="flex gap-1 md:flex-col">
            {items
              .filter((item) => item.show)
              .map((item) => (
                <li key={item.key}>
                  {/* A full page load on purpose: every screen re-reads the session and the data. */}
                  <a
                    href={item.href}
                    aria-current={item.key === active ? "page" : undefined}
                    className={`${linkClass} ${item.key === active ? "bg-muted font-medium" : ""}`}
                  >
                    <Icon name={item.key} className="size-[18px]" />
                    {t(item.key)}
                  </a>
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
    </div>
  );
}
