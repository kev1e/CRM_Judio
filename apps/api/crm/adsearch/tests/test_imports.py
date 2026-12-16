"""Channels and known days from a file (D069): tests carried over from the Ads
Parser Mini App. Every channel here is made up."""

import io
import zipfile
from datetime import date, datetime
from typing import Any

import pytest
from openpyxl import Workbook

from crm.adsearch import imports
from crm.adsearch.imports import (
    Analysis,
    ImportFileError,
    Mapping,
    analyze,
    check_xlsx_archive,
    detect_kind,
    detect_mapping,
    parse_date,
    read_csv,
    read_xlsx,
)
from crm.adsearch.models import AdChannel, AdKnownDate
from crm.adsearch.tests.test_channels import client_of
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import PermissionDeniedError
from crm.tasks.tests.test_tasks import World, world  # noqa: F401

pytestmark = pytest.mark.django_db

CSV = "channel;publication_date;contact\n@chan_one;10.12.2025;a@b.c\nhttps://t.me/chan_one;2025-12-12;x\nchan_two;25/12/2025;y\n@bad!;10.12.2025;z\n"


def xlsx_bytes(sheets: dict[str, list[list[Any]]]) -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)  # type: ignore[arg-type]
    for name, rows in sheets.items():
        sheet = workbook.create_sheet(name)
        for row in rows:
            sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def run(rows: list[list[Any]], **chosen: Any) -> tuple[Mapping, Analysis]:
    mapping = detect_mapping(rows, Mapping(**chosen))
    return mapping, analyze(rows, mapping)


def test_csv_with_a_bom_semicolons_and_several_date_forms() -> None:
    mapping, found = run(read_csv(("﻿" + CSV).encode()))
    assert (mapping.channel_col, mapping.date_col, mapping.has_header) == (0, 1, True)
    assert (found.valid_rows, found.invalid_rows, found.unique_channels, found.unique_dates) == (
        3,
        1,
        2,
        3,
    )
    assert found.records[2][2] == date(2025, 12, 25)  # DD/MM/YYYY
    # Other columns (contacts) are never kept.
    assert all(len(record) == 3 for record in found.records)
    assert found.errors == [
        {"row": 5, "channel": "@bad!", "date": "10.12.2025", "error": "invalid_format"}
    ]


def test_duplicates_and_bad_rows_do_not_stop_the_rest() -> None:
    rows = read_csv(
        b"channel,publication_date\n@chan_one,10.12.2026\nchan_one,2026-12-10\n@x,10.12.2026\n"
        b"@chan_two,32.13.2026\n@chan_two,\n@chan_two,11.12.2026\n"
    )
    _, found = run(rows)
    # A channel with no day is a valid row: the channel alone is imported.
    assert (found.total_rows, found.valid_rows, found.duplicate_rows, found.invalid_rows) == (
        6,
        3,
        1,
        2,
    )
    assert {error["row"]: error["error"] for error in found.errors} == {
        4: "invalid_format",
        5: "invalid_date",
    }


def test_no_heading_and_columns_chosen_by_hand() -> None:
    rows = read_csv(b"1\t@chan_one\t10.12.2026\n2\t@chan_two\t11.12.2026\n")
    mapping, found = run(rows)
    assert not mapping.has_header
    assert (mapping.channel_col, mapping.date_col, found.valid_rows) == (1, 2, 2)
    rows = read_csv(b"name,when,link\nA,10.12.2026,@chan_one\n")
    _, found = run(rows, channel_col=2, date_col=1)
    assert found.valid_rows == 1
    # A file of channels alone.
    mapping, found = run(read_csv(b"@chan_one\n@chan_two\n"))
    assert (mapping.date_col, found.valid_rows, found.unique_dates) == (-1, 2, 0)


def test_days_with_slashes_that_read_two_ways_must_be_settled() -> None:
    rows = read_csv(b"channel,date\n@chan_one,05/06/2026\n")
    _, found = run(rows)
    assert found.needs_date_order
    _, found = run(rows, date_order="mdy")
    assert found.records[0][2] == date(2026, 5, 6)
    # One day that reads only one way settles the whole column.
    rows = read_csv(b"channel,date\n@chan_one,05/06/2026\n@chan_one,25/06/2026\n")
    _, found = run(rows)
    assert not found.needs_date_order
    assert found.records[0][2] == date(2026, 6, 5)


def test_how_a_day_is_read() -> None:
    assert parse_date(datetime(2026, 12, 10, 15, 0), None)[0] == date(2026, 12, 10)
    assert parse_date("2026-12-10 14:00", None)[0] == date(2026, 12, 10)
    assert parse_date("31.02.2026", None)[0] is None
    assert parse_date(46000, None)[0] is None


def test_xlsx_dates_sheets_and_formulas() -> None:
    data = xlsx_bytes(
        {
            "Лист1": [
                ["Канал", "Дата"],
                ["@chan_one", datetime(2026, 12, 10)],
                ["@chan_two", "=TODAY()"],
                ["=A2", "10.12.2026"],
            ],
            "Other": [["channel", "publication_date"], ["@chan_three", "01.12.2026"]],
        }
    )
    sheets, name, rows = read_xlsx(data, None)
    assert (sheets, name) == (["Лист1", "Other"], "Лист1")
    _, found = run(rows)
    assert (found.valid_rows, found.invalid_rows) == (1, 2)
    # A formula is never worked out: its row is an error.
    assert all(error["error"] == "formula" for error in found.errors)
    _, _, other = read_xlsx(data, "Other")
    assert run(other)[1].records[0][1] == "chan_three"


def test_broken_and_unsupported_files() -> None:
    for filename, data in (
        ("data.xlsx", b"not a zip at all"),
        ("macro.xlsm", b"PK\x03\x04"),
        ("doc.pdf", b"%PDF"),
        ("sheet.csv.exe", b"a,b"),
    ):
        with pytest.raises(ImportFileError):
            detect_kind(filename, data)
    with pytest.raises(ImportFileError) as error:
        read_xlsx(b"PK\x03\x04" + b"\x00" * 100, None)
    assert error.value.code == "corrupted_file"
    with pytest.raises(ImportFileError):
        read_csv(b"\x00\x01\x02binary\x00")


def test_a_zip_bomb_and_macros_are_refused() -> None:
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<x/>")
        archive.writestr("xl/workbook.xml", "<x/>")
        archive.writestr("xl/worksheets/sheet1.xml", b"0" * (30 * 1024 * 1024))
    with pytest.raises(ImportFileError) as error:
        check_xlsx_archive(bomb.getvalue())
    assert error.value.code == "zip_bomb"
    macro = io.BytesIO()
    with zipfile.ZipFile(macro, "w") as archive:
        archive.writestr("[Content_Types].xml", "<x/>")
        archive.writestr("xl/workbook.xml", "<x/>")
        archive.writestr("xl/vbaProject.bin", b"x")
    with pytest.raises(ImportFileError) as error:
        check_xlsx_archive(macro.getvalue())
    assert error.value.code == "unsupported_format"


def test_too_many_rows() -> None:
    with pytest.raises(ImportFileError) as error:
        read_csv(("c,d\n" + "@chan_one,10.12.2026\n" * 20).encode(), 10)
    assert error.value.code == "too_many_rows"


def test_the_import_itself(world: World) -> None:  # noqa: F811
    shown = imports.preview(
        actor=world.olga, filename="list.csv", data=CSV.encode(), mapping=Mapping()
    )
    assert (shown.kind, shown.analysis.valid_rows, shown.analysis.invalid_rows) == ("csv", 3, 1)
    # Looking changes nothing.
    assert not AdChannel.objects.exists()

    done = imports.confirm(
        actor=world.olga, filename="list.csv", data=CSV.encode(), mapping=Mapping()
    )
    assert (done.channels_added, done.channels_existing, done.dates_added, done.invalid_rows) == (
        2,
        0,
        3,
        1,
    )
    one = AdChannel.objects.get(lookup_key="chan_one")
    assert sorted(one.known_dates.values_list("day", flat=True)) == [
        date(2025, 12, 10),
        date(2025, 12, 12),
    ]
    assert set(AdKnownDate.objects.values_list("source", flat=True)) == {"import"}
    assert AuditEvent.objects.get(action="adsearch.imported").metadata == {
        "channels": 2,
        "dates": 3,
        "kind": "csv",
    }

    # The same file again adds nothing.
    again = imports.confirm(
        actor=world.pavel, filename="list.csv", data=CSV.encode(), mapping=Mapping()
    )
    assert (
        again.channels_added,
        again.channels_existing,
        again.dates_added,
        again.dates_duplicates,
    ) == (
        0,
        2,
        0,
        3,
    )

    with pytest.raises(ImportFileError) as error:
        imports.confirm(
            actor=world.olga,
            filename="",
            data=b"channel,date\n@chan_nine,05/06/2025\n",
            mapping=Mapping(),
        )
    assert error.value.code == "date_order_required"
    for wrong, code in (
        (b"   ", "empty_file"),
        (b"x" * (imports.MAX_UPLOAD_BYTES + 1), "file_too_large"),
    ):
        with pytest.raises(ImportFileError) as error:
            imports.preview(actor=world.olga, filename="a.csv", data=wrong, mapping=Mapping())
        assert error.value.code == code
    # A day in the future is not imported; its channel is.
    imports.confirm(
        actor=world.olga, filename="", data=b"@chan_future,01.01.2099\n", mapping=Mapping()
    )
    assert not AdChannel.objects.get(lookup_key="chan_future").known_dates.exists()

    for stranger in (world.anna, world.zoya, Actor.system("worker")):
        with pytest.raises(PermissionDeniedError):
            imports.preview(actor=stranger, filename="a.csv", data=CSV.encode(), mapping=Mapping())
        with pytest.raises(PermissionDeniedError):
            imports.confirm(actor=stranger, filename="a.csv", data=CSV.encode(), mapping=Mapping())


def test_api(world: World) -> None:  # noqa: F811
    from django.core.files.uploadedfile import SimpleUploadedFile

    olga, anna = client_of(world.olga), client_of(world.anna)
    url = "/api/v1/ad-search/import"
    origin = {"Origin": "http://127.0.0.1:3000"}

    def send(client: Any, **fields: Any) -> Any:
        return client.post(url, fields, format="multipart", headers=origin)

    def csv_file() -> SimpleUploadedFile:
        return SimpleUploadedFile("list.csv", CSV.encode(), content_type="text/csv")

    assert send(anna, file=csv_file()).status_code == 403
    assert send(olga).status_code == 400

    shown = send(olga, file=csv_file())
    assert shown.status_code == 200
    body = shown.json()
    assert (body["kind"], body["valid_rows"], body["invalid_rows"], body["imported"]) == (
        "csv",
        3,
        1,
        None,
    )
    assert body["headers"] == ["channel", "publication_date", "contact"]
    assert (body["mapping"]["channel_col"], body["mapping"]["date_col"]) == (0, 1)
    assert body["preview"][0]["parsed_date"] == "2025-12-10"
    assert [row["status"] for row in body["preview"]] == ["ok", "ok", "ok", "error"]
    assert body["row_errors"][0]["error"] == "invalid_format"
    assert not AdChannel.objects.exists()

    done = send(olga, file=csv_file(), confirm="true")
    assert done.json()["imported"] == {
        "channels_added": 2,
        "channels_existing": 0,
        "dates_added": 3,
        "dates_duplicates": 0,
        "invalid_rows": 1,
    }
    # A pasted table works like a file.
    pasted = send(olga, text="@chan_five\t01.12.2025\n@chan_six\t02.12.2025", confirm="true")
    assert pasted.json()["imported"]["channels_added"] == 2

    macro = SimpleUploadedFile("list.xlsm", b"PK\x03\x04", content_type="application/zip")
    refused = send(olga, file=macro)
    assert (refused.status_code, refused.json()["error"]["code"]) == (400, "unsupported_format")
