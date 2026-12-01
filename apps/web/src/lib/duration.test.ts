import { describe, expect, it } from "vitest";

import { durationParts } from "./duration";

describe("durationParts", () => {
  it.each([
    [0, { unit: "none" }],
    [59, { unit: "none" }],
    [60, { unit: "minutes", minutes: 1 }],
    [59 * 60 + 59, { unit: "minutes", minutes: 59 }],
    [3600, { unit: "hours", hours: 1, minutes: 0 }],
    [5 * 3600 + 10 * 60, { unit: "hours", hours: 5, minutes: 10 }],
    [24 * 3600, { unit: "days", days: 1, hours: 0 }],
    [3 * 86400 + 7 * 3600 + 30 * 60, { unit: "days", days: 3, hours: 7 }],
    [-5, { unit: "none" }],
  ])("%i seconds", (seconds, expected) => {
    expect(durationParts(seconds)).toEqual(expected);
  });
});
