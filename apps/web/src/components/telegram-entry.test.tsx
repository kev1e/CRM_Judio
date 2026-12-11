import { screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { TelegramEntry } from "./telegram-entry";

const fetchMock = vi.fn<typeof fetch>();
const replace = vi.fn();
const DATA = "auth_date=1&user=%7B%22id%22%3A7%7D&hash=abc";

function open(hash: string) {
  vi.stubGlobal("location", { hash, replace, pathname: "/tg", search: "" });
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
  replace.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("TelegramEntry", () => {
  it("signs in with Telegram's launch data and goes on", async () => {
    open(`#tgWebAppData=${encodeURIComponent(DATA)}&tgWebAppVersion=8.0`);
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    renderWithIntl(<TelegramEntry to="/?view=all&task=t-1" />);

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/?view=all&task=t-1"));
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe("/api/v1/auth/telegram-app");
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({ init_data: DATA });
  });

  it("outside Telegram just goes on, to this site only", async () => {
    open("");
    renderWithIntl(<TelegramEntry to="https://evil.example/" />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("says so when the Telegram account is not bound", async () => {
    open(`#tgWebAppData=${encodeURIComponent(DATA)}`);
    fetchMock.mockResolvedValue(
      Response.json(
        { error: { code: "telegram_not_bound", message: "", details: null } },
        { status: 403 },
      ),
    );
    renderWithIntl(<TelegramEntry to={null} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("не привязан");
    expect(replace).not.toHaveBeenCalled();
    expect(screen.queryByRole("link")).toBeNull();
  });
});
