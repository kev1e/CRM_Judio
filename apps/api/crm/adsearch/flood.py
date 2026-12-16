"""Telegram's "wait" for the whole account (FloodWait), kept in the database.

Every request checks it first, and a pause, a restart or a new search cannot get
around it. There is no rotation of accounts or proxies, and there must not be.
"""

from datetime import datetime, timedelta

from django.utils import timezone

from crm.adsearch.models import AdSearchState


def state() -> AdSearchState:
    return AdSearchState.objects.get_or_create(pk=1)[0]


def until() -> datetime | None:
    deadline = state().flood_until
    return deadline if deadline is not None and deadline > timezone.now() else None


def remaining() -> int:
    """Whole seconds still to wait; 0 when requests are allowed."""
    deadline = until()
    if deadline is None:
        return 0
    return int((deadline - timezone.now()).total_seconds()) + 1


def block(seconds: int) -> datetime:
    """Telegram asked to wait: remember until when."""
    deadline = timezone.now() + timedelta(seconds=int(seconds) + 1)
    state()
    AdSearchState.objects.filter(pk=1).update(flood_until=deadline)
    return deadline


def note_account(error: str) -> None:
    """How the last use of the account went: "" or a short error code."""
    state()
    AdSearchState.objects.filter(pk=1).update(account_error=error[:40], checked_at=timezone.now())
