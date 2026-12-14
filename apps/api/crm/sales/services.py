"""Sales and debts (owner's request, D062): the figures of the company's Google
spreadsheet shown as a dashboard.

* The spreadsheet is the source of truth. The worker copies its sales sheet
  every 10 minutes; nothing is edited in the CRM.
* Who reads (`sales.read`): department managers, whoever stands at the top of
  the company, the administrator — the same people as the «Таблицы» section.
* "Earned in a month" is every sale dated in that month, paid or not; the paid
  part and the debt are shown beside it.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Min, Q, QuerySet, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from crm.access import services as access
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import PermissionDeniedError
from crm.sales import gateway
from crm.sales.gateway import Cell
from crm.sales.models import Sale, SalesSync

READ = "sales.read"
MONTHS_SHOWN = 12
TOP_DEBTORS = 5
TOP_BUYERS = 15
BUYERS_OFFERED = 300
# A person may ask for a fresh copy no more often than this.
REFRESH_PAUSE = timedelta(seconds=60)

# The headings of the sales sheet the CRM reads; other columns are ignored.
_CHANNEL, _DAY, _AMOUNT, _STATUS, _BUYER = "Канал", "Дата", "Сумма, ₽", "Статус", "Покупатель"
_HEADINGS = (_CHANNEL, _DAY, _AMOUNT, _STATUS, _BUYER)
_DEBT, _PAID = "ДОЛГ", "ОПЛАЧЕНО"
# Day zero of the spreadsheet's serial dates.
_EPOCH = date(1899, 12, 30)
_MAX_AMOUNT = Decimal("999999999999")


def can_read(actor: Actor) -> bool:
    return bool(access.department_scope(actor, READ))


def _today() -> date:
    return timezone.now().astimezone(ZoneInfo(settings.NOTIFICATION_TIME_ZONE)).date()


def _text(cell: Cell | None) -> str:
    return " ".join(str(cell).split()) if isinstance(cell, str) else ""


def _day(cell: Cell | None) -> date | None:
    if isinstance(cell, bool):
        return None
    if isinstance(cell, int | float):
        if not 1 <= cell <= 200_000:
            return None
        return _EPOCH + timedelta(days=int(cell))
    try:
        return datetime.strptime(_text(cell), "%d.%m.%Y").date()
    except ValueError:
        return None


def _amount(cell: Cell | None) -> Decimal | None:
    if isinstance(cell, bool) or cell is None:
        return None
    raw = str(cell) if isinstance(cell, int | float) else "".join(cell.split()).replace(",", ".")
    try:
        amount = Decimal(raw).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    return amount if amount.is_finite() and abs(amount) <= _MAX_AMOUNT else None


class SheetFormatError(Exception):
    """The sheet has no heading the CRM expects."""


def parse(rows: list[list[Cell]]) -> tuple[list[Sale], int]:
    """Sales out of the sheet's lines, and how many lines could not be read.
    Wholly empty lines (the sheet is longer than its data) are not counted."""
    if not rows:
        raise SheetFormatError()
    heading = [_text(cell) for cell in rows[0]]
    if any(name not in heading for name in _HEADINGS):
        raise SheetFormatError()
    at = {name: heading.index(name) for name in _HEADINGS}

    def cell(row: list[Cell], name: str) -> Cell | None:
        return row[at[name]] if at[name] < len(row) else None

    sales: list[Sale] = []
    skipped = 0
    for row in rows[1:]:
        channel = _text(cell(row, _CHANNEL))
        day = _day(cell(row, _DAY))
        amount = _amount(cell(row, _AMOUNT))
        if not channel and day is None and amount is None:
            continue
        if not channel or day is None or amount is None:
            skipped += 1
            continue
        status = _text(cell(row, _STATUS)).upper()[:50]
        sales.append(
            Sale(
                channel=channel[:200],
                day=day,
                amount=amount,
                status=status,
                is_debt=status == _DEBT,
                is_paid=status == _PAID,
                buyer=_text(cell(row, _BUYER))[:200] or "—",
            )
        )
    return sales, skipped


def state() -> SalesSync:
    return SalesSync.objects.get_or_create(pk=1)[0]


def sync() -> SalesSync:
    """Read the sheet and replace the copy. On any failure the previous copy
    stays and the reason is kept for the screen."""
    now = timezone.now()
    error = ""
    sales: list[Sale] = []
    skipped = 0
    try:
        sales, skipped = parse(gateway.get_gateway().rows())
    except gateway.SheetNotConfiguredError:
        error = "not_configured"
    except gateway.SheetRefusedError:
        error = "refused"
    except gateway.SheetUnavailableError:
        error = "unavailable"
    except SheetFormatError:
        error = "format"
    with transaction.atomic():
        SalesSync.objects.get_or_create(pk=1)
        current = SalesSync.objects.select_for_update().get(pk=1)
        current.attempted_at = now
        current.error = error
        if not error:
            Sale.objects.all().delete()
            Sale.objects.bulk_create(sales, batch_size=1000)
            current.synced_at = now
            current.rows = len(sales)
            current.skipped = skipped
        current.save()
    return current


def refresh(*, actor: Actor) -> SalesSync:
    """A person asks for a fresh copy now."""
    if not can_read(actor):
        raise PermissionDeniedError()
    current = state()
    if current.attempted_at and timezone.now() - current.attempted_at < REFRESH_PAUSE:
        return current
    current = sync()
    audit.record(
        actor=actor,
        action="sales.refreshed",
        entity_type="sales",
        entity_id="1",
        metadata={"rows": current.rows, "error": current.error},
    )
    return current


@dataclass(frozen=True, slots=True)
class Debtor:
    name: str
    amount: Decimal
    count: int
    oldest: date | None


@dataclass(frozen=True, slots=True)
class MonthPoint:
    month: date
    total: Decimal
    last_year: Decimal
    # Of `total`: what is paid, what is still owed, and how many sales it is.
    paid: Decimal
    debt: Decimal
    count: int


@dataclass(frozen=True, slots=True)
class BuyerLine:
    name: str
    amount: Decimal
    count: int
    debt: Decimal


@dataclass(frozen=True, slots=True)
class Dashboard:
    sync: SalesSync
    configured: bool
    channels: list[str]
    buyers: list[str]
    channel: str
    buyer: str
    debt_total: Decimal
    debt_count: int
    debtors: list[Debtor]
    debt_other: Decimal
    month: date
    month_total: Decimal
    month_paid: Decimal
    month_debt: Decimal
    month_count: int
    month_last_year: Decimal
    months: list[MonthPoint] = field(default_factory=list)
    top_buyers: list[BuyerLine] = field(default_factory=list)


def _shift(month: date, by: int) -> date:
    index = month.year * 12 + month.month - 1 + by
    return date(index // 12, index % 12 + 1, 1)


def _sum(queryset: QuerySet[Sale], **conditions: object) -> Decimal:
    total: Decimal | None = queryset.filter(**conditions).aggregate(total=Sum("amount"))["total"]
    return total or Decimal(0)


def dashboard(*, actor: Actor, channel: str = "", buyer: str = "") -> Dashboard:
    """Everything the screen shows, narrowed to a channel and/or a buyer."""
    if not can_read(actor):
        raise PermissionDeniedError()
    everything = Sale.objects.all()
    channels = list(everything.order_by("channel").values_list("channel", flat=True).distinct())
    buyers = [
        row["buyer"]
        for row in everything.values("buyer")
        .annotate(total=Sum("amount"))
        .order_by("-total", "buyer")[:BUYERS_OFFERED]
    ]
    sales = everything
    if channel:
        sales = sales.filter(channel=channel)
    if buyer:
        sales = sales.filter(buyer=buyer)

    debts = sales.filter(is_debt=True)
    by_debtor = list(
        debts.values("buyer")
        .annotate(total=Sum("amount"), count=Count("id"), oldest=Min("day"))
        .order_by("-total", "buyer")
    )
    debtors = [
        Debtor(name=row["buyer"], amount=row["total"], count=row["count"], oldest=row["oldest"])
        for row in by_debtor[:TOP_DEBTORS]
    ]
    debt_total = sum((row["total"] for row in by_debtor), Decimal(0))

    month = _today().replace(day=1)
    in_month = sales.filter(day__gte=month, day__lt=_shift(month, 1))
    first = _shift(month, -(MONTHS_SHOWN - 1))
    rows = {
        row["month"]: row
        for row in sales.filter(day__gte=_shift(first, -12), day__lt=_shift(month, 1))
        .annotate(month=TruncMonth("day"))
        .values("month")
        .annotate(
            total=Sum("amount"),
            paid=Sum("amount", filter=Q(is_paid=True)),
            debt=Sum("amount", filter=Q(is_debt=True)),
            count=Count("id"),
        )
    }
    by_month = {one: row["total"] for one, row in rows.items()}
    months = [
        MonthPoint(
            month=one,
            total=by_month.get(one, Decimal(0)),
            last_year=by_month.get(_shift(one, -12), Decimal(0)),
            paid=(rows[one]["paid"] if one in rows else None) or Decimal(0),
            debt=(rows[one]["debt"] if one in rows else None) or Decimal(0),
            count=rows[one]["count"] if one in rows else 0,
        )
        for one in (_shift(first, step) for step in range(MONTHS_SHOWN))
    ]
    top = (
        sales.filter(day__gte=first, day__lt=_shift(month, 1))
        .values("buyer")
        .annotate(
            total=Sum("amount"), count=Count("id"), debt=Sum("amount", filter=Q(is_debt=True))
        )
        .order_by("-total", "buyer")[:TOP_BUYERS]
    )
    return Dashboard(
        sync=state(),
        configured=gateway.is_configured(),
        channels=channels,
        buyers=buyers,
        channel=channel,
        buyer=buyer,
        debt_total=debt_total,
        debt_count=sum(row["count"] for row in by_debtor),
        debtors=debtors,
        debt_other=debt_total - sum((one.amount for one in debtors), Decimal(0)),
        month=month,
        month_total=_sum(in_month),
        month_paid=_sum(in_month, is_paid=True),
        month_debt=_sum(in_month, is_debt=True),
        month_count=in_month.count(),
        month_last_year=by_month.get(_shift(month, -12), Decimal(0)),
        months=months,
        top_buyers=[
            BuyerLine(
                name=row["buyer"],
                amount=row["total"],
                count=row["count"],
                debt=row["debt"] or Decimal(0),
            )
            for row in top
        ],
    )
