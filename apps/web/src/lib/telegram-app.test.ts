import { describe, expect, it, vi } from "vitest";

import { announceReady, launchData, safeTarget } from "./telegram-app";

describe("telegram mini app helpers", () => {
  it("reads the launch data from the fragment", () => {
    const data = "auth_date=1&user=%7B%22id%22%3A7%7D&hash=abc";
    const hash = `#tgWebAppData=${encodeURIComponent(data)}&tgWebAppVersion=8.0&tgWebAppPlatform=ios`;
    expect(launchData(hash)).toBe(data);
    expect(launchData("")).toBeNull();
    expect(launchData("#something=else")).toBeNull();
    expect(launchData(`#tgWebAppData=${"a".repeat(5000)}`)).toBeNull();
  });

  it("goes on only to a page of this site", () => {
    expect(safeTarget("/?view=all&task=abc")).toBe("/?view=all&task=abc");
    expect(safeTarget("/sales")).toBe("/sales");
    for (const wrong of [
      null,
      "",
      "https://evil.example/",
      "//evil.example/",
      "/\\evil.example",
      "javascript:alert(1)",
      "sales",
      "/tg",
      "/tg?to=/tg",
    ]) {
      expect(safeTarget(wrong)).toBe("/");
    }
  });

  it("tells Telegram the page is ready, and survives its absence", () => {
    const postEvent = vi.fn();
    announceReady({ TelegramWebviewProxy: { postEvent } });
    expect(postEvent.mock.calls.map((call) => call[0])).toEqual([
      "web_app_ready",
      "web_app_expand",
    ]);
    const notify = vi.fn();
    announceReady({ external: { notify } });
    expect(notify).toHaveBeenCalledTimes(2);
    expect(() => announceReady({})).not.toThrow();
  });
});
