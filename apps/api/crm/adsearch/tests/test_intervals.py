"""Which stretches of time a search reads (D069): tests carried over from the Ads
Parser Mini App."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from crm.adsearch.intervals import build_intervals, match_known_dates, merge, subtract

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
MSK = "Europe/Moscow"


def utc(
    year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0
) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


def test_exact_date_uses_local_day_bounds_in_utc() -> None:
    iv = build_intervals("exact_date", known_dates=[date(2026, 12, 10)], tz_name=MSK, now=NOW)
    assert [(i.start, i.end) for i in iv] == [(utc(2026, 12, 9, 21), utc(2026, 12, 10, 21))]


def test_timezone_changes_bounds() -> None:
    iv = build_intervals(
        "exact_date", known_dates=[date(2026, 12, 10)], tz_name="Asia/Vladivostok", now=NOW
    )
    assert iv[0].start == utc(2026, 12, 9, 14)


def test_date_range_with_offsets_and_merge() -> None:
    iv = build_intervals(
        "date_range",
        known_dates=[date(2026, 12, 10), date(2026, 12, 12), date(2026, 11, 1)],
        tz_name=MSK,
        now=NOW,
        days_before=1,
        days_after=2,
    )
    assert len(iv) == 2  # 9..14 Dec merged, 31 Oct..3 Nov separate; newest first
    assert iv[0].start == utc(2026, 12, 8, 21)
    assert iv[0].end == utc(2026, 12, 14, 21)
    assert iv[1].start == utc(2026, 10, 30, 21)
    assert iv[1].end == utc(2026, 11, 3, 21)


def test_adjacent_days_merge_and_future_is_clipped() -> None:
    iv = build_intervals(
        "exact_date",
        known_dates=[date(2026, 12, 15), date(2026, 12, 16), date(2026, 12, 20)],
        tz_name=MSK,
        now=NOW,
    )
    assert len(iv) == 1
    assert iv[0].start == utc(2026, 12, 14, 21)
    assert iv[0].end == NOW


def test_rolling_periods() -> None:
    d30 = build_intervals("last_30_days", known_dates=[], tz_name=MSK, now=NOW)[0]
    assert d30.start == utc(2026, 11, 16, 21)
    assert d30.end == NOW
    d90 = build_intervals("last_90_days", known_dates=[], tz_name=MSK, now=NOW)[0]
    assert d90.start == utc(2026, 9, 17, 21)
    year = build_intervals("last_year", known_dates=[], tz_name=MSK, now=NOW)[0]
    assert year.start == utc(2025, 12, 15, 21)
    full = build_intervals("full_history", known_dates=[], tz_name=MSK, now=NOW)[0]
    assert full.start is None
    assert full.end == NOW


def test_custom_period_inclusive() -> None:
    iv = build_intervals(
        "custom_period",
        known_dates=[],
        tz_name=MSK,
        now=NOW,
        date_from=date(2026, 12, 1),
        date_to=date(2026, 12, 3),
    )[0]
    assert iv.start == utc(2026, 11, 30, 21)
    assert iv.end == utc(2026, 12, 3, 21)


def test_combined_has_no_overlap() -> None:
    iv = build_intervals(
        "combined",
        known_dates=[date(2026, 12, 10)],
        tz_name=MSK,
        now=NOW,
        days_before=1,
        days_after=1,
        extra_period="last_30_days",
    )
    known = [i for i in iv if i.kind == "known"]
    extra = [i for i in iv if i.kind == "extra"]
    assert iv[0].kind == "known"
    assert len(known) == 1
    assert len(extra) == 2
    for e in extra:
        window = known[0]
        assert window.start is not None
        assert e.end <= window.start or (e.start is not None and e.start >= window.end)


def test_merge_and_subtract() -> None:
    a = merge(
        [
            (utc(2026, 1, 1), utc(2026, 1, 3)),
            (utc(2026, 1, 2), utc(2026, 1, 5)),
            (utc(2026, 2, 1), utc(2026, 2, 2)),
        ]
    )
    assert a == [(utc(2026, 1, 1), utc(2026, 1, 5)), (utc(2026, 2, 1), utc(2026, 2, 2))]
    assert subtract([(None, utc(2026, 3, 1))], a) == [
        (None, utc(2026, 1, 1)),
        (utc(2026, 1, 5), utc(2026, 2, 1)),
        (utc(2026, 2, 2), utc(2026, 3, 1)),
    ]


def test_match_known_dates_boundaries() -> None:
    tz = ZoneInfo(MSK)
    known = [date(2026, 12, 10)]
    assert match_known_dates(utc(2026, 12, 9, 21, 0), known, tz, 0, 0) == [(date(2026, 12, 10), 0)]
    assert match_known_dates(utc(2026, 12, 9, 20, 59, 59), known, tz, 0, 0) == []
    assert match_known_dates(utc(2026, 12, 10, 21, 0), known, tz, 0, 0) == []
    assert match_known_dates(utc(2026, 12, 11, 9), known, tz, 0, 2) == [(date(2026, 12, 10), 1)]
