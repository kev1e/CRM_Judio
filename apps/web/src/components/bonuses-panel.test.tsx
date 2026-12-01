import type { Bonus, BonusList } from "@crm/contracts";
import { screen, waitFor, within } from "@testing-library/react";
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
  amount: "15000.00",
  currency: "RUB",
  can_remove: false,
  awarded_by: olga,
  created_at: "2026-11-21T09:00:00Z",
};

function list(overrides: Partial<BonusList> = {}): BonusList {
  return {
    results: [forSite],
    can_award: false,
    candidates: [],
    can_configure: false,
    ...overrides,
  };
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
    expect(row.getByText(/15\s000\s₽/)).toBeInTheDocument();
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
    await user.type(form.getByLabelText("Размер премии"), "250");
    await user.selectOptions(form.getByLabelText("Валюта"), "Доллар ($)");
    await user.type(form.getByLabelText("За что"), "За отчёт");
    await user.click(form.getByRole("button", { name: "Выдать премию" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Премия добавлена.");
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/bonuses");
    expect(JSON.parse(String(init?.body))).toEqual({
      employee_id: "u-anna",
      awarded_on: "2026-11-28",
      reason: "За отчёт",
      amount: "250",
      currency: "USD",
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
    await user.type(screen.getByLabelText("Размер премии"), "100");
    await user.type(screen.getByLabelText("За что"), "За отчёт");
    await user.click(screen.getByRole("button", { name: "Выдать премию" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Дата премии не может быть в будущем.",
    );
    expect(screen.getByRole("form", { name: "Новая премия" })).toBeInTheDocument();
  });

  it("removes a bonus only after confirmation, and only where it is allowed", async () => {
    const user = userEvent.setup();
    vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    const other: Bonus = { ...forSite, id: "b-3", employee: olga, reason: "Чужая" };
    renderWithIntl(
      <BonusesPanel initial={list({ results: [{ ...forSite, can_remove: true }, other] })} />,
    );
    expect(screen.queryByRole("button", { name: "Удалить премию: Ольга Смирнова" })).toBeNull();

    await user.click(screen.getByRole("button", { name: "Удалить премию: Анна Петрова" }));
    expect(fetchMock).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Удалить премию: Анна Петрова" }));

    await waitFor(() => expect(screen.queryByText("За запуск сайта")).toBeNull());
    expect(screen.getByText("Чужая")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/bonuses/b-1");
    expect(init?.method).toBe("DELETE");
  });

  it("lets the administrator open every department to a manager", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(Response.json({ ...olga, sees_all: true }));
    renderWithIntl(
      <BonusesPanel
        initial={list({ can_configure: true })}
        initialViewers={[{ ...olga, sees_all: false }]}
      />,
    );

    const section = within(screen.getByRole("region", { name: "Кто видит премии всех отделов" }));
    await user.click(section.getByRole("checkbox", { name: "Ольга Смирнова" }));

    await waitFor(() =>
      expect(section.getByRole("checkbox", { name: "Ольга Смирнова" })).toBeChecked(),
    );
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/bonuses/viewers/u-olga");
    expect(init?.method).toBe("PATCH");
    expect(JSON.parse(String(init?.body))).toEqual({ sees_all: true });
  });

  it("does not show that setting to anybody else", () => {
    renderWithIntl(<BonusesPanel initial={list()} />);

    expect(screen.queryByRole("checkbox")).toBeNull();
  });
});
