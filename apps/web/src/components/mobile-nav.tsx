"use client";

import Link from "next/link";
import { type ReactNode, useState } from "react";

import { Icon } from "@/components/icons";
import { NavPending, TabBody } from "@/components/nav-pending";
import type { NavKey } from "@/components/app-shell";

export type MobileNavItem = { key: Exclude<NavKey, "profile">; href: string; label: string };

const tabClass =
  "flex min-h-12 flex-1 flex-col items-center justify-center gap-0.5 rounded-lg px-1 text-[11px] leading-tight focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

/**
 * The sections on a phone (D064): the main ones as a bar under the thumb, the
 * rest behind «Ещё». Hidden from the tablet width up, where the side list is.
 */
export function MobileNav({
  label,
  moreLabel,
  closeLabel,
  primary,
  rest,
  active,
  profile,
  children,
}: {
  label: string;
  moreLabel: string;
  closeLabel: string;
  primary: MobileNavItem[];
  rest: MobileNavItem[];
  active: NavKey;
  /** The link to one's own profile, shown at the top of «Ещё». */
  profile: ReactNode;
  /** The sign-out button, at the bottom of «Ещё». */
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const inRest = active === "profile" || rest.some((item) => item.key === active);

  return (
    <div className="md:hidden">
      {open ? (
        <>
          <button
            type="button"
            aria-label={closeLabel}
            onClick={() => setOpen(false)}
            className="fixed inset-0 z-30 bg-black/50"
          />
          <div
            id="mobile-more"
            className="theme fixed inset-x-0 bottom-[calc(3.5rem+max(1rem,env(safe-area-inset-bottom)))] z-40 flex max-h-[70dvh] flex-col gap-2 overflow-y-auto rounded-t-2xl border-t border-border bg-background p-3 shadow-2xl"
          >
            {profile}
            <ul className="grid grid-cols-2 gap-1.5">
              {rest.map((item) => (
                <li key={item.key}>
                  <Link
                    prefetch={false}
                    href={item.href}
                    onClick={() => setOpen(false)}
                    aria-current={item.key === active ? "page" : undefined}
                    className={`flex min-h-12 items-center gap-2.5 rounded-lg border border-border px-3 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring ${item.key === active ? "bg-muted font-medium" : ""}`}
                  >
                    <Icon name={item.key} className="size-[18px] shrink-0" />
                    <span className="min-w-0 flex-1 break-words">{item.label}</span>
                    <NavPending />
                  </Link>
                </li>
              ))}
            </ul>
            {children}
          </div>
        </>
      ) : null}
      <nav
        aria-label={label}
        // Kept away from the edges: a phone's rounded corners and the home bar eat
        // the taps there.
        className="theme fixed inset-x-0 bottom-0 z-40 flex gap-0.5 border-t border-border bg-background px-5 pt-1.5 pb-[max(1rem,env(safe-area-inset-bottom))]"
      >
        {primary.map((item) => (
          // Only the screen is fetched, not the whole page (D065); the server still
          // reads the session and the data anew for every screen.
          <Link
            prefetch={false}
            key={item.key}
            onClick={() => setOpen(false)}
            href={item.href}
            aria-current={item.key === active ? "page" : undefined}
            className={`relative ${tabClass} ${item.key === active ? "font-semibold text-primary" : "text-muted-foreground"}`}
          >
            <TabBody>
              <Icon name={item.key} className="size-[22px]" />
              <span className="max-w-full truncate">{item.label}</span>
            </TabBody>
            <NavPending className="absolute top-1 right-1/4" />
          </Link>
        ))}
        <button
          type="button"
          aria-expanded={open}
          aria-controls="mobile-more"
          onClick={() => setOpen((value) => !value)}
          className={`${tabClass} ${inRest || open ? "font-semibold text-primary" : "text-muted-foreground"}`}
        >
          <Icon name="more" className="size-[22px]" />
          {moreLabel}
        </button>
      </nav>
    </div>
  );
}
