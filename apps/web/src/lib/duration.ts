export type DurationParts =
  | { unit: "none" }
  | { unit: "minutes"; minutes: number }
  | { unit: "hours"; hours: number; minutes: number }
  | { unit: "days"; days: number; hours: number };

/**
 * A length of time in the two largest units that matter: days and hours, hours
 * and minutes, or minutes. Less than a minute is "none".
 */
export function durationParts(seconds: number): DurationParts {
  const minutes = Math.floor(Math.max(seconds, 0) / 60);
  if (minutes < 1) {
    return { unit: "none" };
  }
  if (minutes < 60) {
    return { unit: "minutes", minutes };
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return { unit: "hours", hours, minutes: minutes % 60 };
  }
  return { unit: "days", days: Math.floor(hours / 24), hours: hours % 24 };
}
