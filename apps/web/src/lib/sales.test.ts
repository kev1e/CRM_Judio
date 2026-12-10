import { describe, expect, it } from "vitest";

import { changePercent, money, monthName, niceMax, ringSlices, yearOf } from "./sales";

describe("sales helpers", () => {
  it("formats money and months in Russian", () => {
    expect(money(1234567).replace(/\s/g, " ")).toBe("1 234 567 ₽");
    expect(monthName("2026-12-01")).toBe("декабрь 2026");
    expect(monthName("2026-01-01", "short")).toBe("янв");
    expect(yearOf("2025-03-01")).toBe(2025);
  });

  it("compares with a year before only when there is a base", () => {
    expect(changePercent(150, 100)).toBe(50);
    expect(changePercent(50, 100)).toBe(-50);
    expect(changePercent(50, 0)).toBeNull();
  });

  it("rounds the top of the axis up", () => {
    expect(niceMax(0)).toBe(1);
    expect(niceMax(8_009_075)).toBe(10_000_000);
    expect(niceMax(180_000)).toBe(200_000);
    expect(niceMax(2_100_000)).toBe(2_500_000);
    expect(niceMax(5000)).toBe(5000);
  });

  it("cuts a ring into shares", () => {
    const box = { cx: 50, cy: 50, outer: 40, inner: 25 };
    const [half, quarter, none, rest] = ringSlices([50, 25, 0, 25], box);
    expect(half?.share).toBe(0.5);
    expect(quarter?.share).toBe(0.25);
    expect(none).toBeNull();
    expect(rest?.share).toBe(0.25);
    // Starts at the top and goes clockwise.
    expect(half?.path.startsWith("M 50.00 10.00")).toBe(true);
    expect(half?.path).toContain("50.00 90.00");
    // One value alone is still a full ring.
    expect(ringSlices([7], box)[0]?.share).toBe(1);
    expect(ringSlices([0, 0], box)).toEqual([null, null]);
  });
});
