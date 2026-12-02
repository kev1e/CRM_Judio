import type { CurrentUser, Me } from "@crm/contracts";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { ProfilePanel } from "./profile-panel";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
vi.mock("@/lib/avatar-image", () => ({
  toAvatar: vi.fn((file: File) =>
    file.type.startsWith("image/") ? Promise.resolve("QUJD") : Promise.reject(new Error("no")),
  ),
}));

const fetchMock = vi.fn<typeof fetch>();

const anna: CurrentUser = {
  id: "u-anna",
  crm_login: "anna",
  display_name: "Анна Петрова",
  avatar_version: null,
};

function me(user: Partial<CurrentUser>): Me {
  return {
    user: { ...anna, ...user },
    session: { expires_at: "2026-12-03T10:00:00Z" },
    permissions: {},
  };
}

function lastCall() {
  const [url, init] = fetchMock.mock.calls.at(-1) ?? [];
  return { url, method: init?.method, body: init?.body ? JSON.parse(String(init.body)) : null };
}

function section(name: string) {
  return within(screen.getByRole(name === "Фотография" ? "region" : "form", { name }));
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
  refresh.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ProfilePanel", () => {
  it("saves a new name without asking for the password", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(Response.json(me({ display_name: "Анна Орлова" })));
    renderWithIntl(<ProfilePanel initial={anna} />);
    const account = section("Имя и логин");
    expect(account.queryByLabelText(/Текущий пароль/)).toBeNull();

    await user.clear(account.getByLabelText("Имя"));
    await user.type(account.getByLabelText("Имя"), "Анна Орлова");
    await user.click(account.getByRole("button", { name: "Сохранить" }));

    expect(await account.findByRole("status")).toHaveTextContent("Сохранено.");
    expect(lastCall()).toEqual({
      url: "/api/v1/auth/me",
      method: "PATCH",
      body: { display_name: "Анна Орлова" },
    });
    expect(refresh).toHaveBeenCalled();
  });

  it("asks for the current password as soon as the login is changed", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(Response.json(me({ crm_login: "anna.new" })));
    renderWithIntl(<ProfilePanel initial={anna} />);
    const account = section("Имя и логин");

    await user.clear(account.getByLabelText("Логин"));
    await user.type(account.getByLabelText("Логин"), "anna.new");
    await user.type(account.getByLabelText(/Текущий пароль/), "old-password-123");
    await user.click(account.getByRole("button", { name: "Сохранить" }));

    await account.findByRole("status");
    expect(lastCall().body).toEqual({
      display_name: "Анна Петрова",
      crm_login: "anna.new",
      current_password: "old-password-123",
    });
    // Saved: the password field is gone again.
    expect(account.queryByLabelText(/Текущий пароль/)).toBeNull();
  });

  it("explains a refusal next to the form it belongs to", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(
      Response.json({ error: { code: "wrong_password", message: "x" } }, { status: 400 }),
    );
    renderWithIntl(<ProfilePanel initial={anna} />);
    const password = section("Пароль");

    await user.type(password.getByLabelText("Текущий пароль"), "nope");
    await user.type(password.getByLabelText("Новый пароль"), "lantern-violet-harbor-58");
    await user.type(password.getByLabelText("Новый пароль ещё раз"), "lantern-violet-harbor-58");
    await user.click(password.getByRole("button", { name: "Сменить пароль" }));

    expect(await password.findByRole("alert")).toHaveTextContent("Текущий пароль указан неверно.");
    expect(section("Имя и логин").queryByRole("alert")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("does not send a new password that was repeated differently", async () => {
    const user = userEvent.setup();
    renderWithIntl(<ProfilePanel initial={anna} />);
    const password = section("Пароль");

    await user.type(password.getByLabelText("Текущий пароль"), "old-password-123");
    await user.type(password.getByLabelText("Новый пароль"), "lantern-violet-harbor-58");
    await user.type(password.getByLabelText("Новый пароль ещё раз"), "lantern-violet-harbor-59");
    await user.click(password.getByRole("button", { name: "Сменить пароль" }));

    expect(await password.findByRole("alert")).toHaveTextContent("не совпадают");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("changes the password and clears the form", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    renderWithIntl(<ProfilePanel initial={anna} />);
    const password = section("Пароль");

    await user.type(password.getByLabelText("Текущий пароль"), "old-password-123");
    await user.type(password.getByLabelText("Новый пароль"), "lantern-violet-harbor-58");
    await user.type(password.getByLabelText("Новый пароль ещё раз"), "lantern-violet-harbor-58");
    await user.click(password.getByRole("button", { name: "Сменить пароль" }));

    expect(await password.findByRole("status")).toHaveTextContent("Пароль изменён.");
    expect(lastCall()).toEqual({
      url: "/api/v1/auth/me/password",
      method: "POST",
      body: { current_password: "old-password-123", new_password: "lantern-violet-harbor-58" },
    });
    expect(password.getByLabelText("Текущий пароль")).toHaveValue("");
  });

  it("uploads a picture, shows it and lets it be removed", async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(Response.json(me({ avatar_version: 1 })))
      .mockResolvedValueOnce(Response.json(me({ avatar_version: null })));
    const { container } = renderWithIntl(<ProfilePanel initial={anna} />);
    const avatar = section("Фотография");
    expect(avatar.queryByRole("button", { name: "Удалить" })).toBeNull();

    await user.upload(
      avatar.getByLabelText("Файл фотографии"),
      new File(["x"], "me.png", { type: "image/png" }),
    );

    expect(await avatar.findByRole("status")).toHaveTextContent("Фотография обновлена.");
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/auth/me/avatar");
    expect(lastCall().body).toEqual({ image: "QUJD" });
    expect(container.querySelector("img")?.getAttribute("src")).toBe(
      "/api/v1/users/u-anna/avatar?v=1",
    );

    await user.click(avatar.getByRole("button", { name: "Удалить" }));
    await avatar.findByRole("button", { name: "Загрузить фотографию" });
    expect(lastCall().method).toBe("DELETE");
    expect(container.querySelector("img")).toBeNull();
  });

  it("refuses a file that is not a picture without calling the server", async () => {
    const user = userEvent.setup({ applyAccept: false });
    renderWithIntl(<ProfilePanel initial={anna} />);
    const avatar = section("Фотография");

    await user.upload(
      avatar.getByLabelText("Файл фотографии"),
      new File(["x"], "notes.txt", { type: "text/plain" }),
    );

    expect(await avatar.findByRole("alert")).toHaveTextContent("Не удалось прочитать фотографию");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
