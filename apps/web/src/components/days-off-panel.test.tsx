import type { DayOffTable } from "@crm/contracts";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { DaysOffPanel } from "./days-off-panel";

const fetchMock = vi.fn<typeof fetch>();

function table(overrides: Partial<DayOffTable> = {}): DayOffTable {
  return {
    month: "2026-12",
    first: "2026-12-01",
    last: "2026-12-31",
    today: "2026-12-10",
    me: "u-anna",
    groups: [
      {
        kind: "department",
        id: "d-sales",
        name: "Продажи",
        people: [
          {
            id: "u-olga",
            name: "Ольга Смирнова",
            days: ["2026-12-12"],
            substitutes: [{ day: "2026-12-12", id: "u-anna", name: "Анна Петрова" }],
            can_edit: false,
          },
          {
            id: "u-anna",
            name: "Анна Петрова",
            days: ["2026-12-05", "2026-12-15"],
            substitutes: [],
            can_edit: true,
          },
        ],
      },
      {
        kind: "project",
        id: "p-site",
        name: "Сайт",
        people: [
          {
            id: "u-anna",
            name: "Анна Петрова",
            days: ["2026-12-05", "2026-12-15"],
            substitutes: [],
            can_edit: true,
          },
        ],
      },
    ],
    ...overrides,
  };
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("DaysOffPanel", () => {
  it("shows a table per department and project with a column per day", () => {
    renderWithIntl(<DaysOffPanel initial={table()} />);

    expect(screen.getByRole("heading", { name: "декабрь 2026 г." })).toBeInTheDocument();
    const sales = within(screen.getByRole("table", { name: "Отдел «Продажи»" }));
    expect(screen.getByRole("table", { name: "Проект «Сайт»" })).toBeInTheDocument();
    expect(sales.getAllByRole("columnheader")).toHaveLength(33);
    expect(sales.getByRole("checkbox", { name: "Ольга Смирнова, 12 декабря" })).toBeChecked();
    expect(sales.getByRole("checkbox", { name: "Ольга Смирнова, 13 декабря" })).not.toBeChecked();
    expect(screen.getByRole("link", { name: /Следующий месяц/ })).toHaveAttribute(
      "href",
      "/days-off?month=2027-01",
    );
    expect(screen.getByRole("link", { name: /Предыдущий месяц/ })).toHaveAttribute(
      "href",
      "/days-off?month=2026-11",
    );
  });

  it("lets nobody tick another person's row or a day that has passed", () => {
    renderWithIntl(<DaysOffPanel initial={table()} />);

    const sales = within(screen.getByRole("table", { name: "Отдел «Продажи»" }));
    expect(sales.getByRole("checkbox", { name: "Ольга Смирнова, 20 декабря" })).toBeDisabled();
    expect(sales.getByRole("checkbox", { name: "Анна Петрова, 5 декабря" })).toBeDisabled();
    expect(sales.getByRole("checkbox", { name: "Анна Петрова, 10 декабря" })).toBeEnabled();
  });

  it("ticks the viewer's own day in every table at once", async () => {
    fetchMock.mockResolvedValueOnce(json({ day: "2026-12-20", off: true }));
    renderWithIntl(<DaysOffPanel initial={table()} />);

    const sales = within(screen.getByRole("table", { name: "Отдел «Продажи»" }));
    await userEvent.click(sales.getByRole("checkbox", { name: "Анна Петрова, 20 декабря" }));

    await waitFor(() => {
      for (const box of screen.getAllByRole("checkbox", { name: "Анна Петрова, 20 декабря" })) {
        expect(box).toBeChecked();
      }
    });
    const [path, init] = fetchMock.mock.calls[0] ?? [];
    expect(path).toBe("/api/v1/days-off");
    expect(JSON.parse(String(init?.body))).toEqual({
      employee_id: "u-anna",
      day: "2026-12-20",
      off: true,
    });
  });

  it("says why a day could not be changed and leaves it as it was", async () => {
    fetchMock.mockResolvedValueOnce(
      json({ error: { code: "day_off_in_past", message: "passed" } }, 400),
    );
    renderWithIntl(<DaysOffPanel initial={table()} />);

    const sales = within(screen.getByRole("table", { name: "Отдел «Продажи»" }));
    await userEvent.click(sales.getByRole("checkbox", { name: "Анна Петрова, 10 декабря" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Прошедший день изменить нельзя.");
    expect(sales.getByRole("checkbox", { name: "Анна Петрова, 10 декабря" })).not.toBeChecked();
  });

  it("lets a manager tick the rows the server opened", async () => {
    fetchMock.mockResolvedValueOnce(json({ day: "2026-12-20", off: true }));
    const opened = table();
    opened.groups[0]!.people[0]!.can_edit = true;
    renderWithIntl(<DaysOffPanel initial={opened} />);

    await userEvent.click(screen.getByRole("checkbox", { name: "Ольга Смирнова, 20 декабря" }));

    const [, init] = fetchMock.mock.calls[0] ?? [];
    expect(JSON.parse(String(init?.body))).toMatchObject({ employee_id: "u-olga", off: true });
  });

  it("shows who covers and lets name somebody of the same table", async () => {
    fetchMock.mockResolvedValueOnce(
      json({ day: "2026-12-15", substitute: { id: "u-olga", name: "Ольга Смирнова" } }),
    );
    renderWithIntl(<DaysOffPanel initial={table()} />);

    const sales = within(screen.getByRole("table", { name: "Отдел «Продажи»" }));
    expect(sales.getByText("Подменяет: Анна Петрова")).toBeInTheDocument();
    // Nobody to choose from in a table where the person is alone.
    const site = within(screen.getByRole("table", { name: "Проект «Сайт»" }));
    expect(site.queryByRole("button")).toBeNull();

    await userEvent.click(
      sales.getByRole("button", { name: "Анна Петрова, 15 декабря: указать, кто подменяет" }),
    );
    const dialog = within(screen.getByRole("dialog", { name: "Кто подменяет" }));
    await userEvent.selectOptions(dialog.getByLabelText("Подменяющий сотрудник"), "u-olga");
    await userEvent.click(dialog.getByRole("button", { name: "Сохранить" }));

    await waitFor(() => {
      expect(
        sales.getByRole("button", {
          name: "Анна Петрова, 15 декабря: подменяет Ольга Смирнова, изменить",
        }),
      ).toHaveTextContent("ОС");
    });
    const [path, init] = fetchMock.mock.calls[0] ?? [];
    expect(path).toBe("/api/v1/days-off/substitute");
    expect(JSON.parse(String(init?.body))).toEqual({
      employee_id: "u-anna",
      day: "2026-12-15",
      substitute_id: "u-olga",
    });
  });
});
