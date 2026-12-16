"""Which stretches of time a search reads (D069, carried over from the Ads Parser
Mini App): UTC intervals [start, end) for every search mode."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from crm.adsearch.models import ScanMode

KNOWN = "known"
EXTRA = "extra"


@dataclass(frozen=True)
class Interval:
    start: datetime | None  # inclusive, UTC; None = beginning of the channel history
    end: datetime  # exclusive, UTC
    kind: str = KNOWN

    def to_json(self) -> dict[str, str | None]:
        return {
            "start": self.start.isoformat() if self.start else None,
            "end": self.end.isoformat(),
            "kind": self.kind,
        }

    @classmethod
    def from_json(cls, d: dict[str, str | None]) -> Interval:
        start, end = d["start"], d["end"]
        assert end is not None  # noqa: S101 - written by to_json
        return cls(
            datetime.fromisoformat(start) if start else None,
            datetime.fromisoformat(end),
            d.get("kind") or KNOWN,
        )


def local_midnight_utc(d: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(d, time.min, tzinfo=tz).astimezone(UTC)


def day_range(first: date, last: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """UTC bounds for local calendar days first..last, both inclusive."""
    return local_midnight_utc(first, tz), local_midnight_utc(last + timedelta(days=1), tz)


def merge(items: list[tuple[datetime | None, datetime]]) -> list[tuple[datetime | None, datetime]]:
    floor = datetime.min.replace(tzinfo=UTC)
    items = sorted(items, key=lambda x: x[0] or floor)
    out: list[tuple[datetime | None, datetime]] = []
    for s, e in items:
        if out and (s or floor) <= out[-1][1]:
            if e > out[-1][1]:
                out[-1] = (out[-1][0], e)
        else:
            out.append((s, e))
    return out


def subtract(
    base: list[tuple[datetime | None, datetime]], cut: list[tuple[datetime | None, datetime]]
) -> list[tuple[datetime | None, datetime]]:
    """base minus cut; both lists must be merged and sorted."""
    floor = datetime.min.replace(tzinfo=UTC)
    out: list[tuple[datetime | None, datetime]] = []
    for s, e in base:
        cur = s
        for cs, ce in cut:
            cs_v = cs or floor
            if ce <= (cur or floor) or cs_v >= e:
                continue
            if cs_v > (cur or floor):
                out.append((cur, cs_v))
            cur = ce
            if cur >= e:
                break
        if (cur or floor) < e:
            out.append((cur, e))
    return out


def subtract_months(d: date, months: int) -> date:
    y, m = d.year, d.month - months
    while m <= 0:
        m += 12
        y -= 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(y, m, day)
        except ValueError:
            continue
    raise ValueError("unreachable")


def period_bounds(
    period: str,
    now: datetime,
    tz: ZoneInfo,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[datetime | None, datetime]:
    """Bounds of a non-date-driven period relative to the job launch time."""
    today = now.astimezone(tz).date()
    if period == ScanMode.FULL_HISTORY.value:
        return None, now
    if period == ScanMode.LAST_30_DAYS.value:
        return local_midnight_utc(today - timedelta(days=29), tz), now
    if period == ScanMode.LAST_90_DAYS.value:
        return local_midnight_utc(today - timedelta(days=89), tz), now
    if period == ScanMode.LAST_YEAR.value:
        return local_midnight_utc(subtract_months(today, 12), tz), now
    if period == ScanMode.CUSTOM_PERIOD.value:
        if date_from is None or date_to is None:
            raise ValueError("custom period requires date_from and date_to")
        s, e = day_range(date_from, date_to, tz)
        return s, min(e, now)
    raise ValueError(f"unknown period {period}")


def known_date_windows(
    known_dates: list[date],
    days_before: int,
    days_after: int,
    tz: ZoneInfo,
    now: datetime,
) -> list[tuple[datetime | None, datetime]]:
    items: list[tuple[datetime | None, datetime]] = []
    for d in known_dates:
        s, e = day_range(d - timedelta(days=days_before), d + timedelta(days=days_after), tz)
        e = min(e, now)  # never scan the future
        if s < e:
            items.append((s, e))
    return merge(items)


def build_intervals(
    mode: str,
    *,
    known_dates: list[date],
    tz_name: str,
    now: datetime,
    days_before: int = 0,
    days_after: int = 0,
    date_from: date | None = None,
    date_to: date | None = None,
    extra_period: str | None = None,
) -> list[Interval]:
    """Returns merged, non-overlapping intervals, newest first."""
    tz = ZoneInfo(tz_name)
    out: list[Interval] = []
    if mode == ScanMode.EXACT_DATE.value:
        out = [Interval(s, e, KNOWN) for s, e in known_date_windows(known_dates, 0, 0, tz, now)]
    elif mode == ScanMode.DATE_RANGE.value:
        out = [
            Interval(s, e, KNOWN)
            for s, e in known_date_windows(known_dates, days_before, days_after, tz, now)
        ]
    elif mode == ScanMode.COMBINED.value:
        known = known_date_windows(known_dates, days_before, days_after, tz, now)
        s, e = period_bounds(
            extra_period or ScanMode.LAST_30_DAYS.value, now, tz, date_from, date_to
        )
        extra = subtract([(s, e)], known) if (s is None or s < e) else []
        # Stage 1: known dates; stage 2: the rest of the period without re-reading stage 1 posts.
        out = [Interval(a, b, KNOWN) for a, b in reversed(known)] + [
            Interval(a, b, EXTRA) for a, b in reversed(extra)
        ]
        return out
    else:
        s, e = period_bounds(mode, now, tz, date_from, date_to)
        if s is None or s < e:
            out = [Interval(s, e, EXTRA)]
    return list(reversed(out))


def match_known_dates(
    published_at: datetime,
    known_dates: list[date],
    tz: ZoneInfo,
    days_before: int,
    days_after: int,
) -> list[tuple[date, int]]:
    """Known dates whose window contains the post; returns (known date, difference in days)."""
    local = published_at.astimezone(tz).date()
    out = []
    for d in known_dates:
        diff = (local - d).days
        if -days_before <= diff <= days_after:
            out.append((d, diff))
    return out
