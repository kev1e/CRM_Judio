import type { Sheet, SheetList } from "@crm/contracts";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { SheetsPanel } from "./sheets-panel";

const fetchMock = vi.fn<typeof fetch>();
const LINK = "https://docs.google.com/spreadsheets/d/" + "a1B2".repeat(11) + "/edit";

const summary: Sheet = {
  id: "s-1",
  name: "Сводная таблица",
  url: LINK,
  added_by: "Ольга Смирнова",
  can_remove: false,
};

function list(overrides: Partial<SheetList> = {}): SheetList {
  return { results: [summary], can_manage: false, ...overrides };
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SheetsPanel", () => {
  it("lists the tables as links that open in Google in a new tab", () => {
    renderWithIntl(<SheetsPanel initial={list()} />);

    const link = screen.getByRole("link", { name: "Открыть таблицу «Сводная таблица»" });
    expect(link).toHaveAttribute("href", LINK);
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.getByText("Добавил(а): Ольга Смирнова")).toBeInTheDocument();
    // Nothing to change for somebody the server gave no such right.
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByLabelText("Название таблицы")).toBeNull();
  });

  it("adds a table", async () => {
    const user = userEvent.setup();
    const added: Sheet = { ...summary, id: "s-2", name: "Бюджет", can_remove: true };
    fetchMock.mockResolvedValueOnce(Response.json(added, { status: 201 }));
    renderWithIntl(<SheetsPanel initial={list({ can_manage: true })} />);

    await user.type(screen.getByLabelText("Название таблицы"), "Бюджет");
    await user.type(screen.getByLabelText("Ссылка на Google Таблицу"), LINK);
    await user.click(screen.getByRole("button", { name: "Добавить таблицу" }));

    expect(
      await screen.findByRole("link", { name: "Открыть таблицу «Бюджет»" }),
    ).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/sheets");
    expect(JSON.parse(String(init?.body))).toEqual({ name: "Бюджет", url: LINK });
    expect(screen.getByRole("button", { name: "Убрать таблицу «Бюджет»" })).toBeInTheDocument();
  });

  it("explains a refused link and removes an own table after a confirmation", async () => {
    const user = userEvent.setup();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    fetchMock
      .mockResolvedValueOnce(
        Response.json({ error: { code: "invalid_sheet_url", message: "x" } }, { status: 400 }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    renderWithIntl(
      <SheetsPanel
        initial={list({ results: [{ ...summary, can_remove: true }], can_manage: true })}
      />,
    );

    await user.type(screen.getByLabelText("Название таблицы"), "Сайт");
    await user.type(screen.getByLabelText("Ссылка на Google Таблицу"), "https://example.com/x");
    await user.click(screen.getByRole("button", { name: "Добавить таблицу" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Google Таблицу");

    await user.click(screen.getByRole("button", { name: "Убрать таблицу «Сводная таблица»" }));
    await waitFor(() => {
      expect(screen.queryByRole("link")).toBeNull();
    });
    expect(screen.getByText("Таблиц пока нет.")).toBeInTheDocument();
  });
});
