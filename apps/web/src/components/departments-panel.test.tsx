import type { Department } from "@crm/contracts";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { DepartmentsPanel, type Person } from "./departments-panel";

const fetchMock = vi.fn<typeof fetch>();

const anna = {
  id: "u-anna",
  crm_login: "anna",
  display_name: "Анна Петрова",
  responsibility: "",
  is_active: true,
};
const olga = {
  id: "u-olga",
  crm_login: "olga",
  display_name: "Ольга Смирнова",
  responsibility: "",
  is_active: true,
};
const people: Person[] = [anna, olga];

const sales: Department = {
  id: "d-sales",
  name: "Продажи",
  is_active: true,
  members: [{ ...anna, is_primary: true }],
  managers: [{ ...olga, is_designated: true }],
  can_edit_members: true,
};

function section(name: string) {
  return within(screen.getByRole("region", { name: new RegExp(name) }));
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("DepartmentsPanel", () => {
  it("shows who belongs to a department and who manages it", () => {
    renderWithIntl(<DepartmentsPanel initialDepartments={[sales]} people={people} canManage />);

    const items = section("Продажи")
      .getAllByRole("listitem")
      .map((item) => item.textContent);
    expect(items).toEqual([
      expect.stringContaining("Ольга Смирнова (ответственный)"),
      expect.stringContaining("Анна Петрова (основной отдел)"),
    ]);
  });

  it("is read-only for somebody who may only look", () => {
    renderWithIntl(
      <DepartmentsPanel
        initialDepartments={[{ ...sales, can_edit_members: false }]}
        people={[]}
        canManage={false}
      />,
    );

    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Название отдела")).not.toBeInTheDocument();
  });

  it("creates a department and shows it", async () => {
    const user = userEvent.setup();
    const support: Department = {
      ...sales,
      id: "d-support",
      name: "Поддержка",
      members: [],
      managers: [],
    };
    fetchMock.mockResolvedValueOnce(Response.json(support, { status: 201 }));
    renderWithIntl(<DepartmentsPanel initialDepartments={[sales]} people={people} canManage />);

    await user.type(screen.getByLabelText("Название отдела"), "Поддержка");
    await user.click(screen.getByRole("button", { name: "Создать" }));

    expect(await screen.findByRole("region", { name: /Поддержка/ })).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/departments");
    expect(JSON.parse(String(init?.body))).toEqual({ name: "Поддержка" });
    expect(screen.getByLabelText("Название отдела")).toHaveValue("");
  });

  it("adds a member, offering only people who are not in the department yet", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(
      Response.json({ ...sales, members: [...sales.members, { ...olga, is_primary: false }] }),
    );
    renderWithIntl(<DepartmentsPanel initialDepartments={[sales]} people={people} canManage />);
    const select = section("Продажи").getByRole("combobox", { name: "Добавить сотрудника" });

    expect(within(select).queryByRole("option", { name: "Анна Петрова" })).toBeNull();
    await user.selectOptions(select, "Ольга Смирнова");
    await user.click(
      within(select.closest("form") as HTMLElement).getByRole("button", { name: "Добавить" }),
    );

    expect(
      await section("Продажи").findByRole("button", { name: "Сделать основным: Ольга Смирнова" }),
    ).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/departments/d-sales/members");
    expect(JSON.parse(String(init?.body))).toEqual({ user_id: "u-olga" });
  });

  it("explains a refusal and changes nothing", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(
      Response.json({ error: { code: "department_is_primary", message: "x" } }, { status: 400 }),
    );
    renderWithIntl(<DepartmentsPanel initialDepartments={[sales]} people={people} canManage />);

    await user.click(section("Продажи").getByRole("button", { name: "Закрыть отдел" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Сначала переведите их в другой отдел.",
    );
    expect(section("Продажи").getByRole("button", { name: "Закрыть отдел" })).toBeInTheDocument();
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({ method: "PATCH" });
  });

  it("removes a manager with a DELETE request", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(Response.json({ ...sales, managers: [] }));
    renderWithIntl(<DepartmentsPanel initialDepartments={[sales]} people={people} canManage />);

    await user.click(section("Продажи").getByRole("button", { name: "Убрать: Ольга Смирнова" }));

    expect(await section("Продажи").findByText("Никого нет")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/departments/d-sales/managers/u-olga");
    expect(init?.method).toBe("DELETE");
  });

  it("offers no changes inside a closed department except reopening it", () => {
    renderWithIntl(
      <DepartmentsPanel
        initialDepartments={[{ ...sales, is_active: false, can_edit_members: false }]}
        people={people}
        canManage
      />,
    );

    expect(section("Продажи").queryByRole("combobox")).not.toBeInTheDocument();
    expect(section("Продажи").getByRole("button", { name: "Открыть отдел" })).toBeEnabled();
  });

  it("deletes a department, handing its work to another one when the server asks", async () => {
    const user = userEvent.setup();
    const support: Department = { ...sales, id: "d-support", name: "Поддержка", members: [] };
    fetchMock
      .mockResolvedValueOnce(
        Response.json({ error: { code: "department_not_empty", message: "x" } }, { status: 400 }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(Response.json({ results: [support] }));
    renderWithIntl(
      <DepartmentsPanel initialDepartments={[sales, support]} people={people} canManage />,
    );

    await user.click(section("Продажи").getByRole("button", { name: "Удалить отдел" }));
    await user.click(section("Продажи").getByRole("button", { name: "Удалить навсегда" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Выберите отдел");
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/departments/d-sales");

    await user.selectOptions(
      section("Продажи").getByRole("combobox", { name: /Кому передать/ }),
      "Поддержка",
    );
    await user.click(section("Продажи").getByRole("button", { name: "Удалить навсегда" }));

    await waitFor(() => expect(screen.queryByRole("region", { name: /Продажи/ })).toBeNull());
    const [url, init] = fetchMock.mock.calls[1] ?? [];
    expect(url).toBe("/api/v1/departments/d-sales?transfer_to=d-support");
    expect(init?.method).toBe("DELETE");
  });

  it("renames a department and explains a name that is taken", async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(
        Response.json({ error: { code: "department_name_taken", message: "x" } }, { status: 400 }),
      )
      .mockResolvedValueOnce(Response.json({ ...sales, name: "Отдел продаж" }));
    renderWithIntl(<DepartmentsPanel initialDepartments={[sales]} people={people} canManage />);

    await user.click(section("Продажи").getByRole("button", { name: "Переименовать" }));
    const field = section("Продажи").getByLabelText("Новое название отдела");
    expect(field).toHaveValue("Продажи");
    await user.clear(field);
    await user.type(field, "Поддержка");
    await user.click(section("Продажи").getByRole("button", { name: "Сохранить" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("уже есть");
    // Refused: the form stays open with what was typed.
    expect(section("Продажи").getByLabelText("Новое название отдела")).toHaveValue("Поддержка");

    await user.clear(field);
    await user.type(field, "Отдел продаж");
    await user.click(section("Продажи").getByRole("button", { name: "Сохранить" }));

    expect(await screen.findByRole("region", { name: /Отдел продаж/ })).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[1] ?? [];
    expect(url).toBe("/api/v1/departments/d-sales");
    expect(init?.method).toBe("PATCH");
    expect(JSON.parse(String(init?.body))).toEqual({ name: "Отдел продаж" });
    expect(screen.queryByLabelText("Новое название отдела")).toBeNull();
  });

  it("lets the department's own manager add and remove employees, and nothing else", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(Response.json(sales));
    renderWithIntl(
      <DepartmentsPanel initialDepartments={[sales]} people={people} canManage={false} />,
    );

    const own = section("Продажи");
    expect(own.queryByRole("button", { name: "Переименовать" })).toBeNull();
    expect(own.queryByRole("button", { name: /Сделать основным/ })).toBeNull();
    expect(own.getByRole("button", { name: "Убрать: Анна Петрова" })).toBeInTheDocument();
    expect(own.queryByRole("button", { name: "Убрать: Ольга Смирнова" })).toBeNull();
    expect(own.getByText(/его руководитель получит уведомление/)).toBeInTheDocument();

    const select = own.getByRole("combobox", { name: "Добавить сотрудника" });
    await user.selectOptions(select, "Ольга Смирнова");
    await user.click(
      within(select.closest("form") as HTMLElement).getByRole("button", { name: "Добавить" }),
    );
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/departments/d-sales/members");
    expect(JSON.parse(String(init?.body))).toMatchObject({ user_id: olga.id });
  });
});
