import type { SalesDashboard } from "@crm/contracts";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { SalesDashboardPanel } from "./sales-dashboard";

const fetchMock = vi.fn<typeof fetch>();

function board(overrides: Partial<SalesDashboard> = {}): SalesDashboard {
  return {
    sync: {
      configured: true,
      synced_at: "2026-12-10T09:00:00Z",
      error: "",
      rows: 5,
      skipped: 0,
    },
    channels: ["Канал А", "Канал Б"],
    buyers: ["Агентство 1", "Агентство 2"],
    channel: "",
    buyer: "",
    debt_total: 80000,
    debt_count: 2,
    debtors: [
      { name: "Агентство 2", amount: 50000, count: 1, oldest: "2026-12-05" },
      { name: "Агентство 1", amount: 20000, count: 1, oldest: null },
    ],
    debt_other: 10000,
    month: "2026-12-01",
    month_total: 180000,
    month_paid: 100000,
    month_debt: 80000,
    month_count: 3,
    month_last_year: 120000,
    months: [
      { month: "2026-11-01", total: 20000, last_year: 0, paid: 20000, debt: 0, count: 1 },
      {
        month: "2026-12-01",
        total: 180000,
        last_year: 120000,
        paid: 100000,
        debt: 80000,
        count: 3,
      },
    ],
    top_buyers: [
      { name: "Агентство 1", amount: 130000, count: 2, debt: 30000 },
      { name: "Агентство 2", amount: 50000, count: 1, debt: 0 },
    ],
    ...overrides,
  };
}

function answer(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

const flat = (text: string | null) => (text ?? "").replace(/\s/g, " ");

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SalesDashboardPanel", () => {
  it("shows the month, the debt and the buyers", () => {
    renderWithIntl(<SalesDashboardPanel initial={board()} />);

    const earned = screen.getByRole("heading", { name: "Заработано за декабрь 2026" });
    const tile = earned.closest("section");
    expect(flat(tile?.textContent ?? null)).toContain("180 000 ₽");
    expect(flat(tile?.textContent ?? null)).toContain("Оплачено100 000 ₽");
    expect(flat(tile?.textContent ?? null)).toContain("(+50%)");

    const debts = within(screen.getByRole("region", { name: "Долг по покупателям" }));
    expect(debts.getByText("Агентство 2")).toBeInTheDocument();
    expect(debts.getByText("Остальные")).toBeInTheDocument();
    expect(debts.getByText("63%")).toBeInTheDocument();

    const buyers = within(screen.getByRole("region", { name: "Покупатели за 12 месяцев" }));
    expect(buyers.getAllByRole("row")).toHaveLength(3);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks the server again when a channel is chosen", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(answer(board({ channel: "Канал Б", debt_total: 5 })));
    renderWithIntl(<SalesDashboardPanel initial={board()} />);

    await user.selectOptions(screen.getByLabelText("Канал"), "Канал Б");
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      "/api/v1/sales-stats?channel=%D0%9A%D0%B0%D0%BD%D0%B0%D0%BB+%D0%91",
    );
    await waitFor(() => expect(screen.getByLabelText("Канал")).toHaveValue("Канал Б"));
  });

  it("says why there is no data", () => {
    renderWithIntl(
      <SalesDashboardPanel
        initial={board({
          sync: { configured: false, synced_at: null, error: "", rows: 0, skipped: 0 },
          debtors: [],
          debt_other: 0,
          debt_total: 0,
          top_buyers: [],
        })}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Источник не подключён");
    expect(screen.getByText("Данные ещё не загружались.")).toBeInTheDocument();
    expect(screen.getByText("Долгов нет.")).toBeInTheDocument();
  });

  it("fetches a fresh copy on request", async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(answer(board().sync))
      .mockResolvedValueOnce(answer(board({ debt_count: 77 })));
    renderWithIntl(<SalesDashboardPanel initial={board()} />);

    await user.click(screen.getByRole("button", { name: "Обновить" }));
    expect(await screen.findByText("Неоплаченных размещений: 77")).toBeInTheDocument();
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({ method: "POST" });
  });

  it("copies one month as text and all months as a table", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    renderWithIntl(<SalesDashboardPanel initial={board({ channel: "Канал А" })} />);

    const months = within(screen.getByRole("region", { name: "Цифры по месяцам" }));
    // Newest first.
    expect(months.getAllByRole("row")[1]).toHaveTextContent("декабрь 2026");

    await user.click(months.getByRole("button", { name: "Копировать декабрь 2026" }));
    expect(writeText).toHaveBeenLastCalledWith(
      [
        "Декабрь 2026",
        "Канал: Канал А",
        "Продажи: 180 000 ₽",
        "Оплачено: 100 000 ₽",
        "В долг: 80 000 ₽",
        "Размещений: 3",
        "Год назад: 120 000 ₽",
      ].join("\n"),
    );
    expect(months.getByRole("button", { name: "Копировать декабрь 2026" })).toHaveTextContent(
      "Скопировано",
    );

    await user.click(months.getByRole("button", { name: "Копировать все месяцы" }));
    expect(writeText).toHaveBeenLastCalledWith(
      [
        "Канал: Канал А",
        "Месяц\tПродажи\tОплачено\tВ долг\tРазмещений\tГод назад",
        "Ноябрь 2026\t20000\t20000\t0\t1\t0",
        "Декабрь 2026\t180000\t100000\t80000\t3\t120000",
      ].join("\n"),
    );
  });
});
