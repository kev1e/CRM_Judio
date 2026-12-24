import type { AdResult, AdResultList } from "@crm/contracts";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { AdSearchResults } from "./ad-search-results";

const fetchMock = vi.fn<typeof fetch>();
const onError = vi.fn();

function result(overrides: Partial<AdResult> = {}): AdResult {
  return {
    id: 1,
    channel_id: "c-1",
    channel: "@first_channel",
    published_at: "2026-12-11T09:00:00Z",
    short_description: "Курс по дизайну",
    media_type: "photo",
    has_image: true,
    has_video: false,
    views: 900,
    post_url: "https://t.me/first_channel/77",
    ad_score: 100,
    automatic_classification: "ad",
    manual_classification: "",
    manual_by: "",
    checked_at: "2026-12-16T09:00:00Z",
    known_dates: [{ day: "2026-12-11", diff: 0 }],
    ai_verdict: "",
    ai_confidence: null,
    ai_advertiser: "",
    ai_reason: "",
    ...overrides,
  };
}

function list(results: AdResult[], more: Partial<AdResultList> = {}): AdResultList {
  return { results, total: results.length, ads: 1, possible: 2, rejected: 0, native: 0, ...more };
}

/** Answers by address: the list of results, the days, one publication. */
function serve(pages: AdResultList[], days: unknown[] = []) {
  let at = 0;
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input);
    if (url.includes("/date-outcomes")) {
      return Response.json({ results: days });
    }
    if (url.includes("/results?")) {
      const page = pages[Math.min(at, pages.length - 1)];
      at += 1;
      return Response.json(page);
    }
    if (init?.method === "PATCH") {
      return Response.json({
        ...result({ manual_classification: "manual_rejected" }),
        text: "",
        signals: [],
      });
    }
    return Response.json({
      ...result(),
      text: "Реклама. Курс по дизайну <b>не разметка</b>",
      signals: [
        { code: "ad_label", title: "Рекламная маркировка", weight: 100, evidence: "Реклама." },
      ],
    });
  });
}

const urls = () => fetchMock.mock.calls.map((call) => String(call[0]));

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
  onError.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function show() {
  return renderWithIntl(
    <AdSearchResults jobId="j-1" channels={[]} refreshKey="completed:1:2" onError={onError} />,
  );
}

describe("AdSearchResults", () => {
  it("lists what was found with counts and a safe link", async () => {
    serve([
      list([result(), result({ id: 2, post_url: "https://evil.example/x", channel: "@other" })]),
    ]);
    show();

    expect(await screen.findAllByText("Курс по дизайну")).toHaveLength(2);
    expect(screen.getByRole("tab", { name: "Реклама: 1" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Возможная: 2" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Все: 3" })).toBeInTheDocument();
    // Only a link to a Telegram post built by the CRM is offered.
    const links = screen.getAllByRole("link", { name: "Открыть в Telegram" });
    expect(links).toHaveLength(1);
    expect(links[0]).toHaveAttribute("href", "https://t.me/first_channel/77");
    expect(links[0]).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("asks the server again when the tab or the search changes", async () => {
    const user = userEvent.setup();
    serve([list([result()])]);
    show();
    await screen.findByText("Курс по дизайну", { exact: false });

    await user.click(screen.getByRole("tab", { name: "Возможная: 2" }));
    await waitFor(() => expect(urls().some((url) => url.includes("tab=possible"))).toBe(true));
    await user.type(screen.getByLabelText("Поиск по тексту и каналу"), "дизайн");
    await waitFor(() =>
      expect(urls().some((url) => url.includes("q=%D0%B4%D0%B8%D0%B7%D0%B0%D0%B9%D0%BD"))).toBe(
        true,
      ),
    );
  });

  it("opens a publication as plain text and takes a person's verdict", async () => {
    const user = userEvent.setup();
    serve([list([result()]), list([], { ads: 0, rejected: 1 })]);
    show();
    await screen.findByText("Курс по дизайну", { exact: false });

    await user.click(screen.getByRole("button", { name: "Подробнее" }));
    // Text from a channel is never rendered as markup.
    expect(await screen.findByText(/<b>не разметка<\/b>/)).toBeInTheDocument();
    expect(screen.getByText(/Рекламная маркировка \(\+100\)/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Не реклама" }));
    await waitFor(() =>
      expect(screen.getByText("По этим условиям публикаций нет.")).toBeInTheDocument(),
    );
    const patch = fetchMock.mock.calls.find((call) => call[1]?.method === "PATCH");
    expect(String(patch?.[0])).toBe("/api/v1/ad-search/results/1");
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({
      manual_classification: "manual_rejected",
    });
    expect(screen.getByLabelText("Показывать отклонённые (1)")).toBeInTheDocument();
  });

  it("lists the known days for which nothing was found", async () => {
    serve(
      [list([])],
      [
        {
          id: 5,
          channel: "@first_channel",
          day: "2026-12-07",
          status: "not_found",
          messages_checked: 14,
          ads_found: 0,
          possible_ads_found: 0,
          ai_checked: 0,
          ai_failed: 0,
        },
      ],
    );
    show();
    const days = within(
      await screen.findByRole("region", { name: "Известные даты без найденной рекламы" }),
    );
    expect(days.getByText("реклама не найдена")).toBeInTheDocument();
    expect(days.getByText("просмотрено постов: 14")).toBeInTheDocument();
  });

  it("shows what the language model said about a native integration", async () => {
    serve([
      list(
        [
          result({
            automatic_classification: "possible_ad",
            ai_verdict: "native",
            ai_confidence: 80,
            ai_advertiser: "Ромашка",
            ai_reason: "Хвалит чужой сервис.",
          }),
        ],
        { native: 1 },
      ),
    ]);
    renderWithIntl(
      <AdSearchResults
        jobId="j-1"
        channels={[]}
        refreshKey="a"
        onError={onError}
        onChanged={vi.fn()}
      />,
    );
    expect(await screen.findByText("Нативная (ИИ)")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Нативная: 1" })).toBeInTheDocument();
    expect(
      screen.getByText("ИИ, уверенность 80 %: Хвалит чужой сервис. Продвигают: Ромашка."),
    ).toBeInTheDocument();
  });
});
