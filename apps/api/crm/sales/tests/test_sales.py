"""«Продажи и долги» (D062): reading the sheet, the figures, who sees them."""

from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pytest_django.fixtures import Settings as SettingsWrapper
from rest_framework.test import APIClient

from crm.access.permissions import (
    ADMINISTRATOR_GRANTS,
    BASELINE_GRANTS,
    COMPANY_HEAD_GRANTS,
    DEPARTMENT_MANAGER_GRANTS,
    Scope,
)
from crm.audit.models import AuditEvent
from crm.common.actors import Actor
from crm.common.exceptions import PermissionDeniedError
from crm.conftest import STRONG_PASSWORD, Employee
from crm.sales import gateway, services
from crm.sales.fake import FakeSalesGateway
from crm.sales.gateway import Cell
from crm.sales.models import Sale
from crm.sales.tasks import sync as sync_task
from crm.tasks.tests.test_statistics import freeze_time
from crm.tasks.tests.test_tasks import World, world  # noqa: F401
from crm.tasks.tests.test_tasks_api import call, sign_in

pytestmark = pytest.mark.django_db

NOW = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
HEADING: list[Cell] = ["Канал", "Дата", "Время", "Сумма, ₽", "Статус", "Покупатель"]
# 46366 is 10.12.2026 as the spreadsheet counts days.
TABLE: list[list[Cell]] = [
    HEADING,
    ["Канал А", 46366, "10:00", 100000, "ОПЛАЧЕНО", "Агентство 1"],
    ["Канал А", "05.12.2026", "", "50 000", "ДОЛГ ", "Агентство 2"],
    ["Канал Б", "01.12.2026", "", 30000.5, "долг", "Агентство 1"],
    ["Канал Б", "15.12.2025", "", 70000, "ОПЛАЧЕНО", "Агентство 1"],
    ["Канал А", "20.11.2026", "", 20000, "ОПЛАЧЕНО", ""],
    # Unreadable lines: no date, no amount, no channel.
    ["Канал А", "когда-то", "", 1, "ОПЛАЧЕНО", "Агентство 1"],
    ["Канал А", "01.12.2026", "", "много", "ОПЛАЧЕНО", "Агентство 1"],
    ["", "01.12.2026", "", 5, "ОПЛАЧЕНО", "Агентство 1"],
    # The empty tail of the sheet is not an error.
    ["", "", "", "", "", ""],
    [],
]


@pytest.fixture(autouse=True)
def sheet(settings: SettingsWrapper) -> Iterator[type[FakeSalesGateway]]:
    settings.SALES_GATEWAY = "crm.sales.fake.FakeSalesGateway"
    settings.SALES_SPREADSHEET_ID = "spreadsheet"
    settings.GOOGLE_SERVICE_ACCOUNT_KEY = "key"
    FakeSalesGateway.clear()
    FakeSalesGateway.table = TABLE
    try:
        yield FakeSalesGateway
    finally:
        FakeSalesGateway.clear()


def client_of(actor: Actor) -> APIClient:
    assert actor.user is not None
    assert actor.user.telegram_user_id is not None
    return sign_in(
        Employee(
            user=actor.user, password=STRONG_PASSWORD, telegram_user_id=actor.user.telegram_user_id
        )
    )


def test_grants() -> None:
    assert "sales.read" not in BASELINE_GRANTS
    assert DEPARTMENT_MANAGER_GRANTS["sales.read"] is Scope.MANAGED_DEPARTMENTS
    assert COMPANY_HEAD_GRANTS["sales.read"] is Scope.COMPANY
    assert ADMINISTRATOR_GRANTS["sales.read"] is Scope.COMPANY


def test_the_sheet_is_copied() -> None:
    with freeze_time(NOW):
        assert sync_task() == ""
    state = services.state()
    assert (state.rows, state.skipped, state.error, state.synced_at) == (5, 3, "", NOW)
    first = Sale.objects.get(amount=100000)
    assert (first.channel, first.day.isoformat(), first.is_paid, first.is_debt, first.buyer) == (
        "Канал А",
        "2026-12-10",
        True,
        False,
        "Агентство 1",
    )
    assert Sale.objects.get(amount=Decimal("30000.50")).is_debt
    assert Sale.objects.get(amount=50000).status == "ДОЛГ"
    assert Sale.objects.get(amount=20000).buyer == "—"

    # A second reading replaces the copy instead of adding to it.
    services.sync()
    assert Sale.objects.count() == 5


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (gateway.SheetNotConfiguredError(), "not_configured"),
        (gateway.SheetRefusedError(), "refused"),
        (gateway.SheetUnavailableError(), "unavailable"),
    ],
)
def test_a_failed_reading_keeps_the_previous_copy(
    sheet: type[FakeSalesGateway], failure: Exception, code: str
) -> None:
    with freeze_time(NOW):
        services.sync()
    sheet.error = failure
    state = services.sync()
    assert (state.error, state.synced_at, state.rows) == (code, NOW, 5)
    assert Sale.objects.count() == 5


def test_a_sheet_without_the_headings_is_refused(sheet: type[FakeSalesGateway]) -> None:
    services.sync()
    tables: list[list[list[Cell]]] = [
        [],
        [["Канал", "Дата"]],
        [["Что-то", "другое"], ["Канал А", 46366]],
    ]
    for table in tables:
        sheet.table = table
        assert services.sync().error == "format"
    assert Sale.objects.count() == 5


def test_without_settings_nothing_is_read(settings: SettingsWrapper) -> None:
    settings.SALES_GATEWAY = "crm.sales.gateway.GoogleSheetsGateway"
    settings.GOOGLE_SERVICE_ACCOUNT_KEY = ""
    assert services.sync().error == "not_configured"
    # A key that is not a key is the same: nothing is sent anywhere.
    settings.GOOGLE_SERVICE_ACCOUNT_KEY = "not base64 json"
    assert services.sync().error == "not_configured"


def test_the_figures(world: World) -> None:  # noqa: F811
    with freeze_time(NOW):
        services.sync()
        board = services.dashboard(actor=world.admin)
        only_a = services.dashboard(actor=world.admin, channel="Канал А")
        only_two = services.dashboard(actor=world.admin, buyer="Агентство 2")

    assert board.channels == ["Канал А", "Канал Б"]
    assert board.buyers == ["Агентство 1", "Агентство 2", "—"]
    assert (board.debt_total, board.debt_count) == (Decimal("80000.50"), 2)
    assert [(one.name, one.amount, one.count) for one in board.debtors] == [
        ("Агентство 2", Decimal(50000), 1),
        ("Агентство 1", Decimal("30000.50"), 1),
    ]
    assert board.debt_other == 0
    assert board.month.isoformat() == "2026-12-01"
    assert (board.month_total, board.month_paid, board.month_debt, board.month_count) == (
        Decimal("180000.50"),
        Decimal(100000),
        Decimal("80000.50"),
        3,
    )
    assert board.month_last_year == 70000
    assert len(board.months) == 12
    assert board.months[0].month.isoformat() == "2026-01-01"
    assert board.months[-1].total == Decimal("180000.50")
    assert board.months[-1].last_year == 70000
    assert board.months[-2].total == 20000
    last = board.months[-1]
    assert (last.paid, last.debt, last.count) == (Decimal(100000), Decimal("80000.50"), 3)
    assert board.months[0].paid == 0
    assert board.months[0].count == 0
    # The year's buyers; the sale of December 2025 is outside the 12 months.
    assert [(one.name, one.amount, one.debt) for one in board.top_buyers] == [
        ("Агентство 1", Decimal("130000.50"), Decimal("30000.50")),
        ("Агентство 2", Decimal(50000), Decimal(50000)),
        ("—", Decimal(20000), Decimal(0)),
    ]

    assert only_a.month_total == 150000
    assert only_a.debt_total == 50000
    assert only_a.month_last_year == 0
    assert only_a.channels == board.channels
    assert only_two.month_total == 50000
    assert only_two.debt_total == 50000


def test_who_sees_the_figures(world: World) -> None:  # noqa: F811
    for reader in (world.admin, world.olga, world.pavel):
        assert services.can_read(reader)
        services.dashboard(actor=reader)
    for stranger in (world.anna, world.zoya, Actor.system("worker")):
        assert not services.can_read(stranger)
        with pytest.raises(PermissionDeniedError):
            services.dashboard(actor=stranger)
        with pytest.raises(PermissionDeniedError):
            services.refresh(actor=stranger)


def test_a_fresh_copy_on_request(world: World, sheet: type[FakeSalesGateway]) -> None:  # noqa: F811
    with freeze_time(NOW):
        assert services.refresh(actor=world.olga).rows == 5
        # Asked again at once: Google is not asked a second time.
        sheet.table = [HEADING]
        assert services.refresh(actor=world.olga).rows == 5
    with freeze_time(NOW.replace(minute=5)):
        assert services.refresh(actor=world.olga).rows == 0
    events = AuditEvent.objects.filter(action="sales.refreshed")
    assert [event.metadata for event in events.order_by("occurred_at")] == [
        {"rows": 5, "error": ""},
        {"rows": 0, "error": ""},
    ]


def test_api(world: World) -> None:  # noqa: F811
    olga, anna = client_of(world.olga), client_of(world.anna)
    assert call(anna, "get", "/api/v1/sales-stats").status_code == 403
    assert call(anna, "post", "/api/v1/sales-stats/refresh").status_code == 403
    assert call(APIClient(), "get", "/api/v1/sales-stats").status_code in {401, 403}

    refreshed = call(olga, "post", "/api/v1/sales-stats/refresh")
    assert refreshed.status_code == 200
    assert refreshed.json()["rows"] == 5
    assert refreshed.json()["configured"] is True

    with freeze_time(NOW):
        answer = call(olga, "get", "/api/v1/sales-stats?channel=Канал Б")
    assert answer.status_code == 200
    assert answer["Cache-Control"] == "no-store"
    body = answer.json()
    assert body["channel"] == "Канал Б"
    assert body["debt_total"] == 30001
    assert body["debtors"] == [
        {"name": "Агентство 1", "amount": 30001, "count": 1, "oldest": "2026-12-01"}
    ]
    assert body["months"][-1] == {
        "month": "2026-12-01",
        "total": 30001,
        "last_year": 70000,
        "paid": 0,
        "debt": 30001,
        "count": 1,
    }
    assert body["sync"]["error"] == ""
