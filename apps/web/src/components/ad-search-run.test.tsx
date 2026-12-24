import type { AdJob, AdSearch } from "@crm/contracts";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { AdSearchRun } from "./ad-search-run";

const fetchMock = vi.fn<typeof fetch>();
const onError = vi.fn();

function job(overrides: Partial<AdJob> = {}): AdJob {
  return {
    id: "j-1",
    mode: "exact_date",
    status: "running",
    started_by: "Ольга Смирнова",
    created_at: "2026-12-16T09:00:00Z",
    finished_at: null,
    channels_total: 4,
    channels_processed: 1,
    dates_total: 6,
    dates_processed: 2,
    messages_processed: 120,
    ads_found: 3,
    possible_ads_found: 5,
    ai_checked: 0,
    ai_failed: 0,
    errors_count: 0,
    current_channel: "@first_channel",
    rate_limit_until: null,
    active_seconds: 40,
    error_code: "",
    channel_errors: [],
    ...overrides,
  };
}

function state(one: AdJob | null, configured = true): AdSearch {
  return { account: { configured, error: "", flood_until: null, ai: false }, job: one };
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
  onError.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("AdSearchRun", () => {
  it("does not offer a search until the Telegram account is connected", () => {
    renderWithIntl(<AdSearchRun initial={state(null, false)} onError={onError} />);
    expect(screen.getByText(/Telegram-аккаунт ещё не подключён/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Начать поиск" })).toBeDisabled();
  });

  it("starts a search around the known days", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(Response.json(job({ status: "queued" }), { status: 201 }));
    renderWithIntl(<AdSearchRun initial={state(null)} onError={onError} />);

    await user.selectOptions(screen.getByLabelText("Где искать"), "Вокруг известных дат");
    await user.clear(screen.getByLabelText("Дней до даты"));
    await user.type(screen.getByLabelText("Дней до даты"), "2");
    await user.click(screen.getByRole("button", { name: "Начать поиск" }));

    expect(await screen.findByRole("status")).toHaveTextContent("В очереди");
    expect(sent(0)).toEqual({
      path: "/api/v1/ad-search/search",
      method: "POST",
      body: {
        mode: "date_range",
        days_before: 2,
        days_after: 1,
        extra_period: null,
        date_from: null,
        date_to: null,
        native_ads: true,
        max_posts_per_channel: null,
        confirm_unlimited: false,
      },
    });
    // While it runs, the form is replaced by the progress and the controls.
    expect(screen.queryByRole("button", { name: "Начать поиск" })).toBeNull();
  });

  it("asks before reading a whole history without a limit", async () => {
    const user = userEvent.setup();
    const confirm = vi.fn().mockReturnValue(false);
    vi.stubGlobal("confirm", confirm);
    renderWithIntl(<AdSearchRun initial={state(null)} onError={onError} />);

    await user.selectOptions(screen.getByLabelText("Где искать"), "Вся история канала");
    await user.click(screen.getByRole("button", { name: "Начать поиск" }));
    expect(confirm).toHaveBeenCalledTimes(1);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows real progress and pauses the search", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(Response.json(job({ status: "pause_requested" })));
    renderWithIntl(<AdSearchRun initial={state(job())} onError={onError} />);

    expect(screen.getByRole("status")).toHaveTextContent("Идёт поиск");
    expect(screen.getByText("Сейчас: @first_channel")).toBeInTheDocument();
    expect(screen.getByText("Каналов: 1 из 4")).toBeInTheDocument();
    expect(screen.getByText("Реклама: 3")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Пауза" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Останавливается…"));
    expect(sent(0)).toMatchObject({ path: "/api/v1/ad-search/search/j-1/pause", method: "POST" });
    expect(screen.getByRole("button", { name: "Продолжить" })).toBeInTheDocument();
  });

  it("says what could not be read and passes a refusal on", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(Response.json({ error: { code: "no_channels" } }, { status: 400 }));
    renderWithIntl(
      <AdSearchRun
        initial={state(
          job({
            status: "completed_with_errors",
            errors_count: 1,
            channel_errors: [{ channel: "@closed_one", code: "forbidden" }],
          }),
        )}
        onError={onError}
      />,
    );
    expect(screen.getByText(/@closed_one — закрытый канал/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Начать поиск" }));
    await waitFor(() => expect(onError).toHaveBeenLastCalledWith("no_channels"));
  });
});
