"use client";

import { API_PATHS } from "@crm/contracts";
import { createContext, type ReactNode, useContext } from "react";

/** Who has a picture: user id -> its version. Everybody else gets initials. */
export type AvatarVersions = Record<string, number>;

const AvatarsContext = createContext<AvatarVersions>({});

export function AvatarsProvider({
  versions,
  children,
}: {
  versions: AvatarVersions;
  children: ReactNode;
}) {
  return <AvatarsContext.Provider value={versions}>{children}</AvatarsContext.Provider>;
}

export function avatarUrl(userId: string, version: number): string {
  return `${API_PATHS.users}/${userId}/avatar?v=${version}`;
}

/**
 * A round badge of a person: their own picture if they have set one, otherwise
 * their initials on a colour derived from the name.
 */
export function Avatar({
  name,
  userId,
  className = "size-6 text-[10px]",
}: {
  name: string;
  /** With it the person's own picture is shown when there is one. */
  userId?: string;
  className?: string;
}) {
  const versions = useContext(AvatarsContext);
  const version = userId === undefined ? undefined : versions[userId];
  if (userId !== undefined && version !== undefined) {
    return (
      // A tiny image from our own API, not a page asset: next/image adds nothing here.
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={avatarUrl(userId, version)}
        alt=""
        aria-hidden="true"
        className={`inline-block shrink-0 rounded-full object-cover ${className}`}
      />
    );
  }
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
  let hash = 0;
  for (const char of name) {
    hash = (hash * 31 + (char.codePointAt(0) ?? 0)) % 360;
  }
  return (
    <span
      aria-hidden="true"
      className={`inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-white ${className}`}
      style={{ backgroundColor: `hsl(${hash} 45% 45%)` }}
    >
      {initials}
    </span>
  );
}
