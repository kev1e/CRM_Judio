import type { Project } from "@crm/contracts";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { renderWithIntl } from "@/test/render";

import { ParticipationMap } from "./participation-map";

const sales = { id: "d-sales", name: "Продажи" };
const support = { id: "d-support", name: "Поддержка" };
const design = { id: "d-design", name: "Дизайн" };
const anna = { id: "u-anna", name: "Анна Петрова" };
const boris = { id: "u-boris", name: "Борис Ильин" };
const vera = { id: "u-vera", name: "Вера Соколова" };
const dina = { id: "u-dina", name: "Дина Орлова" };

const launch: Project = {
  id: "p-1",
  name: "Запуск продукта",
  departments: [sales],
  is_active: true,
  members: [
    { user: anna, department: sales, is_active: true },
    { user: boris, department: sales, is_active: true },
    { user: vera, department: support, is_active: true },
    { user: dina, department: design, is_active: true },
  ],
  zones: [
    {
      id: "z-1",
      name: "Договоры",
      members: [
        { user: anna, is_responsible: true },
        { user: vera, is_responsible: false },
      ],
    },
  ],
  pending_invitations: [],
  can_manage: true,
};
const site: Project = {
  ...launch,
  id: "p-2",
  name: "Новый сайт",
  members: [{ user: boris, department: sales, is_active: true }],
  zones: [],
};

function show(projects: Project[] = [launch, site], canCreate = true) {
  renderWithIntl(<ParticipationMap projects={projects} canCreate={canCreate} />);
}

function panel(name: string) {
  return within(screen.getByRole("region", { name }));
}

describe("ParticipationMap", () => {
  it("shows the departments of the project, their people and where they work together", () => {
    show();

    const map = within(
      screen.getByRole("img", { name: "Круги отделов проекта «Запуск продукта»" }),
    );
    expect(map.getByText("Продажи")).toBeInTheDocument();
    expect(map.getByText("Поддержка")).toBeInTheDocument();
    expect(map.getByText("Дизайн")).toBeInTheDocument();
    expect(map.getByText("2 участника")).toBeInTheDocument();

    expect(panel("Участники проекта").getByText("4")).toBeInTheDocument();
    const overlaps = panel("Зоны пересечения");
    expect(overlaps.getByText("Продажи + Поддержка")).toBeInTheDocument();
    expect(overlaps.getByText("2 участника")).toBeInTheDocument();
  });

  it("unfolds a department and an overlap in the side panel", async () => {
    show();

    await userEvent.click(panel("Участники проекта").getByRole("button", { name: /Продажи/ }));
    expect(panel("Участники проекта").getByText("Борис Ильин")).toBeInTheDocument();

    await userEvent.click(
      panel("Зоны пересечения").getByRole("button", { name: /Продажи \+ Поддержка/ }),
    );
    expect(panel("Зоны пересечения").getByText("Зоны: Договоры")).toBeInTheDocument();
    expect(panel("Зоны пересечения").getByText("Вера Соколова")).toBeInTheDocument();
  });

  it("switches the project from the list, by search and with the arrows", async () => {
    show();

    await userEvent.click(screen.getByRole("button", { name: "Проект" }));
    await userEvent.type(screen.getByRole("textbox", { name: "Поиск проекта…" }), "сайт");
    const options = screen.getAllByRole("option");
    expect(options).toHaveLength(1);
    await userEvent.click(within(options[0] as HTMLElement).getByRole("button"));

    expect(
      screen.getByRole("img", { name: "Круги отделов проекта «Новый сайт»" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Общих зон пока нет.")).toBeInTheDocument();
    expect(new URL(window.location.href).searchParams.get("project")).toBe("p-2");

    await userEvent.click(screen.getByRole("button", { name: "Следующий проект" }));
    expect(
      screen.getByRole("img", { name: "Круги отделов проекта «Запуск продукта»" }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Предыдущий проект" }));
    expect(
      screen.getByRole("img", { name: "Круги отделов проекта «Новый сайт»" }),
    ).toBeInTheDocument();
  });

  it("offers the same people as a board and as a list", async () => {
    show();

    await userEvent.click(screen.getByRole("tab", { name: "Доска" }));
    const column = within(screen.getByRole("region", { name: "Продажи" }));
    expect(column.getByText("Анна Петрова")).toBeInTheDocument();
    expect(column.getByText("Договоры")).toBeInTheDocument();
    expect(column.getByText("без зоны")).toBeInTheDocument(); // Boris

    await userEvent.click(screen.getByRole("tab", { name: "Список" }));
    const row = within(screen.getByRole("row", { name: /Анна Петрова/ }));
    expect(row.getByText("Договоры (отвечает)")).toBeInTheDocument();
  });

  it("zooms in steps and returns to 100%", async () => {
    show();
    const zoom = screen.getByRole("status", { name: "Масштаб" });

    await userEvent.click(screen.getByRole("button", { name: "Крупнее" }));
    expect(zoom).toHaveTextContent("125%");
    await userEvent.click(screen.getByRole("button", { name: "Мельче" }));
    await userEvent.click(screen.getByRole("button", { name: "Мельче" }));
    expect(zoom).toHaveTextContent("80%");
    await userEvent.click(screen.getByRole("button", { name: "Вернуть на место" }));
    expect(zoom).toHaveTextContent("100%");
  });

  it("links to the project from the menu and offers to create one only to those who may", async () => {
    show([launch], false);

    await userEvent.click(screen.getByRole("button", { name: "Ещё" }));
    expect(screen.getByRole("menuitem", { name: "Открыть проект" })).toHaveAttribute(
      "href",
      "/projects#project-p-1",
    );
    await userEvent.click(screen.getByRole("button", { name: "Проект" }));
    expect(screen.queryByRole("link", { name: "Создать проект" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Следующий проект" })).toBeDisabled();
  });

  it("says so when there is no project to show", () => {
    show([], true);

    expect(screen.getByText("Проектов пока нет.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Создать проект" })).toHaveAttribute(
      "href",
      "/projects",
    );
  });
});
