import type { AdImport } from "@crm/contracts";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithIntl } from "@/test/render";

import { AdSearchImport } from "./ad-search-import";

const fetchMock = vi.fn<typeof fetch>();

function answer(overrides: Partial<AdImport> = {}): AdImport {
  return {
    kind: "csv",
    sheets: [],
    mapping: { sheet: null, has_header: true, channel_col: 0, date_col: 1, date_order: null },
    headers: ["channel", "date"],
    total_rows: 2,
    valid_rows: 1,
    duplicate_rows: 0,
    invalid_rows: 1,
    unique_channels: 1,
    unique_dates: 1,
    needs_date_order: false,
    preview: [
      {
        row: 2,
        channel: "@first",
        date: "05/06/2026",
        parsed_date: "2026-06-05",
        status: "valid",
        error: null,
      },
      { row: 3, channel: "=A2", date: "", parsed_date: null, status: "invalid", error: "formula" },
    ],
    row_errors: [{ row: 3, channel: "=A2", date: "", error: "formula" }],
    imported: null,
    ...overrides,
  };
}

function reply(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

function form(index: number): FormData {
  return fetchMock.mock.calls[index]?.[1]?.body as FormData;
}

const file = () =>
  new File(["channel,date\n@first,05/06/2026\n"], "list.csv", { type: "text/csv" });

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});

describe("AdSearchImport", () => {
  it("shows what was read, asks how the days are written, and imports on confirmation", async () => {
    const onImported = vi.fn();
    fetchMock
      .mockImplementationOnce(() => reply(answer({ needs_date_order: true })))
      .mockImplementationOnce(() =>
        reply(answer({ mapping: { ...answer().mapping, date_order: "dmy" } })),
      )
      .mockImplementationOnce(() =>
        reply(
          answer({
            imported: {
              channels_added: 1,
              channels_existing: 0,
              dates_added: 1,
              dates_duplicates: 0,
              invalid_rows: 1,
            },
          }),
        ),
      )
      .mockImplementationOnce(() => reply({ results: [] }));
    const user = userEvent.setup();
    renderWithIntl(<AdSearchImport onImported={onImported} />);

    await user.upload(screen.getByLabelText("Файл с каналами"), file());
    expect(await screen.findByText(/Строк: 2\. Каналов: 1, дат: 1\./)).toBeInTheDocument();
    expect(screen.getByText("в ячейке формула — они не вычисляются")).toBeInTheDocument();
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe("/api/v1/ad-search/import");
    expect(form(0).get("confirm")).toBeNull();
    // Nothing is imported until the person says how the days are written.
    expect(screen.getByRole("button", { name: "Импортировать" })).toBeDisabled();

    await user.click(screen.getByRole("radio", { name: "День/месяц/год" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(form(1).get("date_order")).toBe("dmy");

    await user.click(await screen.findByRole("button", { name: "Импортировать" }));
    expect(await screen.findByText(/Готово\. Новых каналов: 1/)).toBeInTheDocument();
    expect(form(2).get("confirm")).toBe("true");
    expect(form(2).get("date_order")).toBe("dmy");
    expect((form(2).get("file") as File).name).toBe("list.csv");
    await waitFor(() => expect(onImported).toHaveBeenCalledWith([]));
  });

  it("explains why a file was refused", async () => {
    fetchMock.mockImplementationOnce(() =>
      reply({ error: { code: "unsupported_format", message: "" } }, 400),
    );
    const user = userEvent.setup();
    renderWithIntl(<AdSearchImport onImported={vi.fn()} />);
    await user.upload(screen.getByLabelText("Файл с каналами"), file());
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Подходят только файлы .xlsx и .csv",
    );
  });
});
