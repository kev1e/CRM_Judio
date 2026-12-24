import type { AdChannel, AdSearch } from "@crm/contracts";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { AdSearchPanel } from "./ad-search-panel";

const fetchMock = vi.fn<typeof fetch>();
const IDLE: AdSearch = {
  account: { configured: false, error: "", flood_until: null, ai: false },
  job: null,
};

function channel(overrides: Partial<AdChannel> = {}): AdChannel {
  return {
    id: "c-1",
    name: "@first_channel",
    title: "",
    access_status: "pending",
    is_selected: true,
    known_dates: ["2026-12-01"],
    ...overrides,
  };
}

function sent(index: number) {
  const [url, init] = fetchMock.mock.calls[index] ?? [];
  return {
    path: String(url),
    method: init?.method,
    body: init?.body ? (JSON.parse(String(init.body)) as unknown) : undefined,
  };
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("AdSearchPanel", () => {
  it("lists the channels with their state and known days", () => {
    renderWithIntl(
      <AdSearchPanel
        search={IDLE}
        initial={[
          channel(),
          channel({ id: "c-2", name: "@second", is_selected: false, known_dates: [] }),
        ]}
      />,
    );
    expect(screen.getByText("Каналов: 2, выбрано для поиска: 1")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Искать в канале @first_channel" })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Искать в канале @second" })).not.toBeChecked();
    expect(screen.getAllByText("ещё не проверен в Telegram")).toHaveLength(2);
    expect(screen.getByText("Дат нет")).toBeInTheDocument();
  });

  it("adds a pasted list and says what was not a channel", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(
      Response.json({
        added: [channel({ id: "c-9", name: "@new_channel", known_dates: [] })],
        duplicates: 1,
        invalid: [{ input: "t.me/+invite", code: "invite_link" }],
      }),
    );
    renderWithIntl(<AdSearchPanel initial={[channel()]} search={IDLE} />);

    await user.type(screen.getByRole("textbox", { name: "Каналы" }), "@new_channel t.me/+invite");
    await user.click(screen.getByRole("button", { name: "Добавить" }));

    const report = await screen.findByRole("status");
    expect(report).toHaveTextContent("Добавлено каналов: 1.");
    expect(report).toHaveTextContent("Уже были в списке или повторялись: 1.");
    expect(report).toHaveTextContent("t.me/+invite — пригласительная ссылка не подходит");
    expect(screen.getByText("@new_channel")).toBeInTheDocument();
    expect(sent(0)).toEqual({
      path: "/api/v1/ad-search/channels",
      method: "POST",
      body: { text: "@new_channel t.me/+invite" },
    });
  });

  it("adds and removes a known day and unticks a channel", async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(Response.json(channel({ known_dates: ["2026-11-05", "2026-12-01"] })))
      .mockResolvedValueOnce(Response.json(channel({ known_dates: ["2026-12-01"] })))
      .mockResolvedValueOnce(Response.json(channel({ is_selected: false })));
    renderWithIntl(<AdSearchPanel initial={[channel()]} search={IDLE} />);

    await user.type(screen.getByLabelText("Дата рекламы в канале @first_channel"), "2026-11-05");
    await user.click(screen.getByRole("button", { name: "Добавить дату" }));
    await screen.findByRole("button", { name: /Убрать дату 05\.11\.2026/ });
    expect(sent(0)).toEqual({
      path: "/api/v1/ad-search/channels/c-1/dates",
      method: "POST",
      body: { days: ["2026-11-05"] },
    });

    await user.click(screen.getByRole("button", { name: /Убрать дату 05\.11\.2026/ }));
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: /Убрать дату 05\.11\.2026/ })).toBeNull(),
    );
    expect(sent(1)).toMatchObject({
      path: "/api/v1/ad-search/channels/c-1/dates/2026-11-05",
      method: "DELETE",
    });

    await user.click(screen.getByRole("checkbox", { name: "Искать в канале @first_channel" }));
    await waitFor(() =>
      expect(
        screen.getByRole("checkbox", { name: "Искать в канале @first_channel" }),
      ).not.toBeChecked(),
    );
    expect(sent(2)).toMatchObject({ method: "PATCH", body: { is_selected: false } });
  });

  it("removes a channel after a confirmation and shows a refusal", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("confirm", vi.fn().mockReturnValue(true));
    fetchMock
      .mockResolvedValueOnce(
        Response.json({ error: { code: "permission_denied" } }, { status: 403 }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    renderWithIntl(<AdSearchPanel initial={[channel()]} search={IDLE} />);
    const list = within(screen.getByRole("region", { name: "Каналы" }));

    await user.click(list.getByRole("button", { name: "Убрать канал @first_channel" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Недостаточно прав.");
    expect(list.getByText("@first_channel")).toBeInTheDocument();

    await user.click(list.getByRole("button", { name: "Убрать канал @first_channel" }));
    await waitFor(() => expect(list.queryByText("@first_channel")).toBeNull());
    expect(screen.getByText("Каналов пока нет. Добавьте первый в поле выше.")).toBeInTheDocument();
  });

  it("on a phone: two tabs, and a search is started from a sheet", async () => {
    const user = userEvent.setup();
    renderWithIntl(<AdSearchPanel initial={[channel()]} search={IDLE} />);

    // Nothing has been searched yet: the person starts with the channels.
    expect(screen.getByRole("tab", { name: "Каналы · 1" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    await user.click(screen.getByRole("tab", { name: "Результаты · 0" }));
    expect(screen.getByRole("tab", { name: "Результаты · 0" })).toHaveAttribute(
      "aria-selected",
      "true",
    );

    expect(screen.queryByRole("button", { name: "Закрыть окно нового поиска" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "＋ Новый поиск" }));
    expect(screen.getByRole("heading", { name: "Новый поиск" })).toBeInTheDocument();
    // The modes are buttons to tap, and they drive the same form.
    await user.click(screen.getByRole("radio", { name: /Вокруг дат/ }));
    expect(screen.getByLabelText("Дней до даты")).toBeInTheDocument();
    expect(screen.getByText("Каналов выбрано: 1 из 1.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Закрыть окно нового поиска" }));
    expect(screen.getByRole("button", { name: "＋ Новый поиск" })).toBeInTheDocument();
  });
});
