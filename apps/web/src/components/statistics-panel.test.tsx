import type { EmployeeStatistics } from "@crm/contracts";
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderWithIntl } from "@/test/render";

import { StatisticsPanel } from "./statistics-panel";

const anna: EmployeeStatistics = {
  user: { id: "u-anna", name: "Анна Петрова" },
  completed: 7,
  cancelled: 1,
  waiting: 2,
  in_work: 3,
  waiting_seconds: 2 * 86400 + 5 * 3600,
  in_work_seconds: 9 * 3600 + 30 * 60,
  average_waiting_seconds: 4 * 3600,
  average_in_work_seconds: 45 * 60,
};
const boris: EmployeeStatistics = {
  user: { id: "u-boris", name: "Борис Ильин" },
  completed: 0,
  cancelled: 0,
  waiting: 0,
  in_work: 0,
  waiting_seconds: 0,
  in_work_seconds: 0,
  average_waiting_seconds: null,
  average_in_work_seconds: null,
};

function card(name: string) {
  return within(screen.getByRole("region", { name: new RegExp(name) }));
}

describe("StatisticsPanel", () => {
  it("shows the counts and the time of a person's tasks", () => {
    renderWithIntl(
      <StatisticsPanel rows={[anna]} countedSince="2026-11-30T10:00:00Z" currentUserId="u-x" />,
    );

    const numbers = card("Анна Петрова")
      .getAllByRole("definition")
      .map((item) => item.textContent);
    expect(numbers).toEqual(["7", "1", "2", "3"]);
    const waiting = within(card("Анна Петрова").getByRole("row", { name: /Не начато/ }));
    expect(waiting.getByText("2 д 5 ч")).toBeInTheDocument();
    expect(waiting.getByText("4 ч 0 мин")).toBeInTheDocument();
    const working = within(card("Анна Петрова").getByRole("row", { name: /В работе/ }));
    expect(working.getByText("9 ч 30 мин")).toBeInTheDocument();
    expect(working.getByText("45 мин")).toBeInTheDocument();
    expect(screen.getByText(/Время считается с 30\.11\.2026\./)).toBeInTheDocument();
  });

  it("puts the viewer's own card first and says when there is nothing to average", () => {
    renderWithIntl(
      <StatisticsPanel rows={[anna, boris]} countedSince={null} currentUserId="u-boris" />,
    );

    const names = screen.getAllByRole("heading", { level: 2 }).map((item) => item.textContent);
    expect(names).toEqual(["БИБорис Ильин(вы)", "АПАнна Петрова"]);
    expect(card("Борис Ильин").getAllByText("нет данных")).toHaveLength(2);
    expect(card("Борис Ильин").getAllByText("меньше минуты")).toHaveLength(2);
    expect(screen.getByText(/Время ещё не считалось/)).toBeInTheDocument();
  });
});
