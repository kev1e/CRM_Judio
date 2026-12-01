import { getEnvironmentLabel } from "@/lib/env";

/**
 * Says that this is not the real CRM (a local or test installation), so that
 * nobody mistakes one for the other. Renders nothing when no label is set.
 */
export function EnvironmentBadge({ className = "" }: { className?: string }) {
  const label = getEnvironmentLabel();
  if (label === null) {
    return null;
  }
  return (
    <span
      role="note"
      className={`inline-flex items-center justify-center rounded-lg bg-warning px-2.5 py-1 text-xs font-semibold tracking-wide text-black uppercase ${className}`}
    >
      {label}
    </span>
  );
}
