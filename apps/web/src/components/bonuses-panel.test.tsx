import type { Bonus, BonusList } from "@crm/contracts";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { BonusesPanel } from "./bonuses-panel";

const fetchMock = vi.fn<typeof fetch>();

const anna = { id: "u-anna", name: "Анна Петрова" };
const olga = { id: "u-olga", name: "Ольга Смирнова" };

const forSite: Bonus = {
  id: "b-1",
  employee: anna,
  awarded_on: "2026-11-20",
  reason: "За запуск сайта",
  awarded_by: olga,
  created_at: "2026-11-21T09:00:00Z",
};

function list(overrides: Partial<BonusList> = {}): BonusList {
  return { results: [forSite], can_award: false, candidates: [], ...overrides };
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("BonusesPanel", () => {
  it("shows an employee when and what for, without a way to add", () => {
    renderWithIntl(<BonusesPanel initial={list()} />);

    const row = within(screen.getByRole("row", { name: /Анна Петрова/ }));
    expect(row.getByText("20 ноября 2026 г.")).toBeInTheDocument();
    expect(row.getByText("За запуск сайта")).toBeInTheDocument();
    expect(row.getByText("Ольга Смирнова")).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("says so when there are no bonuses yet", () => {
    renderWithIntl(<BonusesPanel initial={list({ results: [] })} />);

    expect(screen.getByText("Премий пока нет.")).toBeInTheDocument();
  });

  it("lets a manager add a bonus and shows it at once", async () => {
    const user = userEvent.setup();
    const fresh: Bonus = { ...forSite, id: "b-2", awarded_on: "2026-11-28", reason: "За отчёт" };
    fetchMock.mockResolvedValueOnce(Response.json(fresh, { status: 201 }));
    renderWithIntl(<BonusesPanel initial={list({ can_award: true, candidates: [anna] })} />);

    await user.click(screen.getByRole("button", { name: "Добавить премию" }));
    const form = within(screen.getByRole("form", { name: "Новая премия" }));
    await user.selectOptions(form.getByLabelText("Сотрудник"), "Анна Петрова");
    await user.clear(form.getByLabelText("Дата премии"));
    await user.type(form.getByLabelText("Дата премии"), "2026-11-28");
    await user.type(form.getByLabelText("За что"), "За отчёт");
    await user.click(form.getByRole("button", { name: "Выдать премию" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Премия добавлена.");
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/bonuses");
    expect(JSON.parse(String(init?.body))).toEqual({
      employee_id: "u-anna",
      awarded_on: "2026-11-28",
      reason: "За отчёт",
    });
    // The newest one stands first; the form is closed again.
    const reasons = screen.getAllByRole("row").map((row) => row.textContent);
    expect(reasons[1]).toContain("За отчёт");
    expect(reasons[2]).toContain("За запуск сайта");
    expect(screen.queryByRole("form")).toBeNull();
  });

  it("explains a refusal and keeps the form open", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(
      Response.json({ error: { code: "invalid_bonus_date", message: "x" } }, { status: 400 }),
    );
    renderWithIntl(<BonusesPanel initial={list({ can_award: true, candidates: [anna] })} />);

    await user.click(screen.getByRole("button", { name: "Добавить премию" }));
    await user.selectOptions(screen.getByLabelText("Сотрудник"), "Анна Петрова");
    await user.type(screen.getByLabelText("За что"), "За отчёт");
    await user.click(screen.getByRole("button", { name: "Выдать премию" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Дата премии не может быть в будущем.",
    );
    expect(screen.getByRole("form", { name: "Новая премия" })).toBeInTheDocument();
  });
});
