"use client";

import { useLinkStatus } from "next/link";

/**
 * Inside a section link: shows at once that the tap was taken, while the next
 * screen is on its way.
 */
export function NavPending({ className = "" }: { className?: string }) {
  const { pending } = useLinkStatus();
  return pending ? (
    <span
      aria-hidden="true"
      className={`size-1.5 animate-pulse rounded-full bg-primary ${className}`}
    />
  ) : null;
}

/**
 * The inside of a tab of the phone's bar: takes the colour of the chosen tab
 * the moment it is pressed, before the next screen arrives.
 */
export function TabBody({ children }: { children: React.ReactNode }) {
  const { pending } = useLinkStatus();
  return (
    <span
      className={`flex max-w-full flex-col items-center gap-0.5 ${pending ? "font-semibold text-primary" : ""}`}
    >
      {children}
    </span>
  );
}
