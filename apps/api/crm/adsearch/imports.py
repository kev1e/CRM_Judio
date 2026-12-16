"""Channels and known days from an XLSX / CSV file or a pasted table (D069).

Carried over from the Ads Parser Mini App, with its guards: a size limit, checks
of the XLSX archive before it is opened (zip bombs, macros, encryption), and
formulas are never evaluated — a formula cell makes its row an error.

Nothing is kept on the server between the preview and the confirmation: the
browser sends the same file again with the chosen columns.
"""

import csv
import io
import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from django.db import transaction

from crm.adsearch import services
from crm.adsearch.identifiers import IdentifierError, normalize_channel
from crm.adsearch.models import AdChannel, AdKnownDate
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_ROWS = 50_000
MAX_COLUMNS = 50
MAX_ZIP_ENTRIES = 2000
MAX_UNCOMPRESSED_BYTES = 150 * 1024 * 1024
MAX_COMPRESSION_RATIO = 200
PREVIEW_ROWS = 20
MAX_ERRORS = 200

CHANNEL_HEADERS = frozenset(
    {
        "channel",
        "channels",
        "канал",
        "каналы",
        "ссылка",
        "link",
        "url",
        "username",
        "telegram",
        "telegram_channel",
        "telegram channel",
        "канал telegram",
        "telegram-канал",
        "ссылка на канал",
    }
)
DATE_HEADERS = frozenset(
    {
        "publication_date",
        "publication date",
        "date",
        "дата",
        "дата публикации",
        "дата выхода",
        "дата выхода рекламы",
        "published",
        "published_at",
        "published at",
        "дата размещения",
    }
)


class ImportFileError(DomainError):
    """The file as a whole cannot be read. `code` is stable; the screen words it."""

    def __init__(self, code: str) -> None:
        super().__init__(code, "The file cannot be imported.")


class _Formula:
    """Stands in for a formula cell: formulas are never evaluated."""


FORMULA = _Formula()
Row = list[Any]


@dataclass(slots=True)
class Mapping:
    sheet: str | None = None
    # None: decide by the content.
    has_header: bool | None = None
    channel_col: int | None = None
    # None: find it; -1: the file has no column of days.
    date_col: int | None = None
    # "dmy" / "mdy" for days written with slashes; None: not said.
    date_order: str | None = None


@dataclass(slots=True)
class Analysis:
    total_rows: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    invalid_rows: int = 0
    unique_channels: int = 0
    unique_dates: int = 0
    needs_date_order: bool = False
    # (as written, lookup key, day or None)
    records: list[tuple[str, str, date | None]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    preview: list[dict[str, Any]] = field(default_factory=list)
    headers: list[str] = field(default_factory=list)


def detect_kind(filename: str, data: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith((".xlsm", ".xltm", ".xlsb", ".xls")):
        raise ImportFileError("unsupported_format")
    if data[:4] == b"PK\x03\x04":
        if name and not name.endswith(".xlsx"):
            raise ImportFileError("unsupported_format")
        return "xlsx"
    if name.endswith(".xlsx"):
        raise ImportFileError("corrupted_file")
    if name.endswith((".csv", ".txt", ".tsv")) or not name:
        return "csv"
    raise ImportFileError("unsupported_format")


def check_xlsx_archive(data: bytes) -> None:
    """Refuse zip bombs, workbooks with macros and broken ones before the
    spreadsheet library touches the file."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            names = {info.filename for info in infos}
            if len(infos) > MAX_ZIP_ENTRIES:
                raise ImportFileError("zip_bomb")
            total = 0
            for info in infos:
                if info.flag_bits & 0x1:
                    raise ImportFileError("unsupported_format")  # encrypted
                total += info.file_size
                if (
                    info.file_size > 1024 * 1024
                    and info.compress_size
                    and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO
                ):
                    raise ImportFileError("zip_bomb")
                if total > MAX_UNCOMPRESSED_BYTES:
                    raise ImportFileError("zip_bomb")
            if any(name.lower().endswith("vbaproject.bin") for name in names):
                raise ImportFileError("unsupported_format")  # macros
            if "xl/workbook.xml" not in names or "[Content_Types].xml" not in names:
                raise ImportFileError("corrupted_file")
    except zipfile.BadZipFile as error:
        raise ImportFileError("corrupted_file") from error


def read_xlsx(
    data: bytes, sheet: str | None, max_rows: int = MAX_ROWS
) -> tuple[list[str], str, list[Row]]:
    from openpyxl import load_workbook

    check_xlsx_archive(data)
    try:
        workbook = load_workbook(
            io.BytesIO(data), read_only=True, data_only=False, keep_links=False
        )
    except Exception as error:
        raise ImportFileError("corrupted_file") from error
    try:
        sheets = list(workbook.sheetnames)
        if not sheets:
            raise ImportFileError("corrupted_file")
        name = sheet if sheet in sheets else sheets[0]
        rows: list[Row] = []
        for row in workbook[name].iter_rows():
            values: Row = []
            for cell in row[:MAX_COLUMNS]:
                value: Any = cell.value
                if getattr(cell, "data_type", None) == "f" or (
                    isinstance(value, str) and value.startswith("=")
                ):
                    value = FORMULA
                values.append(value)
            if any(value not in (None, "") for value in values):
                rows.append(values)
                if len(rows) > max_rows + 1:
                    raise ImportFileError("too_many_rows")
        return sheets, name, rows
    finally:
        workbook.close()


def read_csv(data: bytes, max_rows: int = MAX_ROWS) -> list[Row]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = data.decode("cp1251")
        except UnicodeDecodeError as error:
            raise ImportFileError("corrupted_file") from error
    if "\x00" in text:
        raise ImportFileError("corrupted_file")
    sample = "\n".join(text.splitlines()[:30])
    counts = {mark: sample.count(mark) for mark in (";", "\t", ",", "|")}
    delimiter = max(counts, key=lambda mark: counts[mark]) if any(counts.values()) else ","
    rows: list[Row] = []
    for row in csv.reader(io.StringIO(text), delimiter=delimiter):
        values: Row = [cell.strip() for cell in row[:MAX_COLUMNS]]
        if any(values):
            rows.append(values)
            if len(rows) > max_rows + 1:
                raise ImportFileError("too_many_rows")
    return rows


def _cell_str(value: Any) -> str:
    if value is None or value is FORMULA:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _looks_like_channel(value: Any) -> bool:
    try:
        normalize_channel(_cell_str(value))
    except IdentifierError:
        return False
    return isinstance(value, str)


_DOT = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$")
_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_SLASH = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def parse_date(value: Any, order: str | None) -> tuple[date | None, bool]:
    """(day, whether it could be read two ways). Understood: DD.MM.YYYY,
    YYYY-MM-DD, days with slashes, and the spreadsheet's own dates."""
    if isinstance(value, datetime):
        return value.date(), False
    if isinstance(value, date):
        return value, False
    if not isinstance(value, str):
        return None, False
    text = re.split(r"[ T]", value.strip(), maxsplit=1)[0]
    try:
        if match := _DOT.match(text):
            return date(int(match[3]), int(match[2]), int(match[1])), False
        if match := _ISO.match(text):
            return date(int(match[1]), int(match[2]), int(match[3])), False
        if match := _SLASH.match(text):
            first, second, year = int(match[1]), int(match[2]), int(match[3])
            if first > 12 >= second:
                return date(year, second, first), False
            if second > 12 >= first:
                return (date(year, first, second), False) if order != "dmy" else (None, False)
            ambiguous = first != second
            day = date(year, first, second) if order == "mdy" else date(year, second, first)
            return day, ambiguous
    except ValueError:
        return None, False
    return None, False


def _is_date(value: Any) -> bool:
    return parse_date(value, "dmy")[0] is not None


def detect_mapping(rows: list[Row], mapping: Mapping) -> Mapping:
    """Fill in what was not chosen: by the headings, or by what the first rows hold."""
    if not rows:
        return mapping
    first = [_cell_str(cell).lower().replace("_", " ").strip() for cell in rows[0]]
    channel = next((i for i, name in enumerate(first) if name in CHANNEL_HEADERS), None)
    day = next((i for i, name in enumerate(first) if name in DATE_HEADERS), None)
    header = channel is not None or day is not None
    sample = rows[1:21] if (header or len(rows) > 1) else rows[:20]
    width = max((len(row) for row in rows[:21]), default=0)

    def score(col: int, test: Callable[[Any], bool]) -> int:
        return sum(1 for row in sample if col < len(row) and test(row[col]))

    if channel is None and width:
        best = max(range(width), key=lambda col: score(col, _looks_like_channel))
        channel = best if score(best, _looks_like_channel) else None
    if day is None and width:
        others = [col for col in range(width) if col != channel]
        if others:
            best = max(others, key=lambda col: score(col, _is_date))
            day = best if score(best, _is_date) else None
    if not header:
        # No heading recognised: the first row is data if it already reads as a record.
        top = rows[0]
        first_is_data = (
            channel is not None
            and channel < len(top)
            and _looks_like_channel(top[channel])
            and (day is None or (day < len(top) and _is_date(top[day])))
        )
        header = not first_is_data
    if mapping.channel_col is None:
        mapping.channel_col = channel
    if mapping.date_col is None:
        mapping.date_col = day if day is not None else -1
    if mapping.channel_col is not None and mapping.channel_col == mapping.date_col:
        mapping.date_col = -1
    if mapping.has_header is None:
        mapping.has_header = header
    return mapping


def analyze(rows: list[Row], mapping: Mapping) -> Analysis:
    result = Analysis()
    if not rows:
        return result
    width = max(len(row) for row in rows[:50])
    if mapping.has_header:
        top = rows[0] + [None] * (width - len(rows[0]))
        result.headers = [_cell_str(cell) or f"#{index + 1}" for index, cell in enumerate(top)]
        data, first_number = rows[1:], 2
    else:
        result.headers = [f"#{index + 1}" for index in range(width)]
        data, first_number = rows, 1
    result.total_rows = len(data)
    channel_col = mapping.channel_col
    if channel_col is None:
        return result
    date_col = mapping.date_col if mapping.date_col is not None and mapping.date_col >= 0 else None
    seen: set[tuple[str, date | None]] = set()
    channels: set[str] = set()
    days: set[date] = set()
    order = mapping.date_order
    # One slash date that reads only one way settles the order for the column.
    if order is None and date_col is not None:
        for row in data:
            value = row[date_col] if date_col < len(row) else None
            if isinstance(value, str) and (match := _SLASH.match(value.strip().split(" ")[0])):
                first, second = int(match[1]), int(match[2])
                if first > 12 >= second:
                    order = "dmy"
                    break
                if second > 12 >= first:
                    order = "mdy"
                    break
    for offset, row in enumerate(data):
        number = first_number + offset
        raw_channel = row[channel_col] if channel_col < len(row) else None
        raw_day = row[date_col] if date_col is not None and date_col < len(row) else None
        error: str | None = None
        key = ""
        day: date | None = None
        if raw_channel is FORMULA or raw_day is FORMULA:
            error = "formula"
        else:
            try:
                key = normalize_channel(_cell_str(raw_channel)).lookup_key
            except IdentifierError as wrong:
                error = "channel_missing" if wrong.code == "empty" else wrong.code
            blank = raw_day in (None, "") or (isinstance(raw_day, str) and not raw_day.strip())
            if error is None and date_col is not None and not blank:
                # A channel without a day is imported as a channel alone.
                day, ambiguous = parse_date(raw_day, order)
                if day is None or not 2013 <= day.year <= 2100:
                    day, error = None, "invalid_date"
                elif ambiguous and order is None:
                    result.needs_date_order = True
        status = "ok"
        if error:
            result.invalid_rows += 1
            status = "error"
            if len(result.errors) < MAX_ERRORS:
                result.errors.append(
                    {
                        "row": number,
                        "channel": _cell_str(raw_channel)[:120],
                        "date": _cell_str(raw_day)[:40],
                        "error": error,
                    }
                )
        elif (key, day) in seen:
            result.duplicate_rows += 1
            status = "duplicate"
        else:
            seen.add((key, day))
            channels.add(key)
            if day is not None:
                days.add(day)
            result.valid_rows += 1
            result.records.append((_cell_str(raw_channel), key, day))
        if len(result.preview) < PREVIEW_ROWS:
            result.preview.append(
                {
                    "row": number,
                    "channel": _cell_str(raw_channel)[:120],
                    "date": _cell_str(raw_day)[:40],
                    "parsed_date": day.isoformat() if day else None,
                    "status": status,
                    "error": error,
                }
            )
    result.unique_channels, result.unique_dates = len(channels), len(days)
    return result


@dataclass(frozen=True, slots=True)
class Preview:
    kind: str
    sheets: list[str]
    mapping: Mapping
    analysis: Analysis

    @property
    def needs_date_order(self) -> bool:
        return self.analysis.needs_date_order and self.mapping.date_order is None


@dataclass(frozen=True, slots=True)
class Imported:
    channels_added: int
    channels_existing: int
    dates_added: int
    dates_duplicates: int
    invalid_rows: int


def _read(filename: str, data: bytes, mapping: Mapping) -> Preview:
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImportFileError("file_too_large")
    if not data.strip():
        raise ImportFileError("empty_file")
    kind = detect_kind(filename, data)
    sheets: list[str] = []
    if kind == "xlsx":
        sheets, mapping.sheet, rows = read_xlsx(data, mapping.sheet)
    else:
        rows = read_csv(data)
    mapping = detect_mapping(rows, mapping)
    return Preview(kind=kind, sheets=sheets, mapping=mapping, analysis=analyze(rows, mapping))


def preview(*, actor: Actor, filename: str, data: bytes, mapping: Mapping) -> Preview:
    """Read the file and say what would be imported. Nothing is changed or kept."""
    services._require(actor)
    return _read(filename, data, mapping)


def confirm(*, actor: Actor, filename: str, data: bytes, mapping: Mapping) -> Imported:
    """Import the channels and their known days. Rows that cannot be read are
    left out and counted; they do not stop the others."""
    services._require(actor)
    assert actor.user is not None  # noqa: S101 - narrowed by _require
    read = _read(filename, data, mapping)
    if read.mapping.channel_col is None:
        raise ImportFileError("no_channel_column")
    if read.needs_date_order:
        raise ImportFileError("date_order_required")
    today = services._today()
    by_channel: dict[str, tuple[str, list[date]]] = {}
    for raw, key, day in read.analysis.records:
        entry = by_channel.setdefault(key, (raw, []))
        if day is not None and services.EARLIEST_DAY <= day <= today:
            entry[1].append(day)
    added = existing = dates_added = dates_duplicates = 0
    with transaction.atomic():
        for key, (raw, days) in by_channel.items():
            norm = normalize_channel(raw)
            channel = services._existing(norm)
            if channel is None:
                channel = AdChannel.objects.create(
                    input_identifier=raw[:255],
                    lookup_key=key,
                    username=norm.username or "",
                    created_by=actor.user,
                )
                added += 1
            else:
                existing += 1
                if not channel.is_selected:
                    channel.is_selected = True
                    channel.save(update_fields=["is_selected"])
            known = set(channel.known_dates.values_list("day", flat=True))
            new = sorted(set(days) - known)
            AdKnownDate.objects.bulk_create(
                AdKnownDate(channel=channel, day=day, source=AdKnownDate.Source.IMPORT)
                for day in new
            )
            dates_added += len(new)
            dates_duplicates += len(set(days)) - len(new)
        audit.record(
            actor=actor,
            action="adsearch.imported",
            entity_type="adsearch",
            entity_id="channels",
            metadata={"channels": added, "dates": dates_added, "kind": read.kind},
        )
    return Imported(
        channels_added=added,
        channels_existing=existing,
        dates_added=dates_added,
        dates_duplicates=dates_duplicates,
        invalid_rows=read.analysis.invalid_rows,
    )
