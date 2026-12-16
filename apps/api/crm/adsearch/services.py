"""«Поиск рекламы» (D069): advertisements in Telegram channels.

The company's Ads Parser Mini App moved into the CRM. This module keeps the
shared list of channels and the days on which an advertisement is known to
have been published; the search itself reads Telegram and lives beside it.

* Who uses the section (`adsearch.use`): department managers, whoever stands
  at the top of the company, the administrator. One list for all of them.
"""

from dataclasses import dataclass, field
from datetime import date
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from crm.access import services as access
from crm.adsearch.identifiers import (
    IdentifierError,
    NormalizedChannel,
    normalize_channel,
    split_identifiers,
)
from crm.adsearch.models import AdChannel, AdKnownDate
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError

USE = "adsearch.use"
MAX_CHANNELS_PER_REQUEST = 2000
MAX_DATES_PER_REQUEST = 366
# Nothing is searched before Telegram existed or after today.
EARLIEST_DAY = date(2013, 8, 1)


def _today() -> date:
    return timezone.now().astimezone(ZoneInfo(settings.NOTIFICATION_TIME_ZONE)).date()


def can_use(actor: Actor) -> bool:
    return bool(access.department_scope(actor, USE))


def _require(actor: Actor) -> None:
    if actor.user is None or not can_use(actor):
        raise PermissionDeniedError()


def channels(actor: Actor) -> QuerySet[AdChannel]:
    _require(actor)
    return AdChannel.objects.prefetch_related("known_dates")


@dataclass(slots=True)
class Added:
    added: list[AdChannel] = field(default_factory=list)
    # Written twice in the list, or already in the section.
    duplicates: int = 0
    # What could not be read as a channel: the text and the stable reason.
    invalid: list[tuple[str, str]] = field(default_factory=list)


def _existing(norm: NormalizedChannel) -> AdChannel | None:
    same = Q(lookup_key=norm.lookup_key)
    if norm.telegram_channel_id:
        same |= Q(telegram_channel_id=norm.telegram_channel_id)
    if norm.username:
        same |= Q(username__iexact=norm.username)
    return AdChannel.objects.filter(same).first()


def add_channels(*, actor: Actor, text: str) -> Added:
    """Add the channels written in `text` (a pasted list). A channel already in
    the section is not added twice; it is ticked for the next search again."""
    _require(actor)
    assert actor.user is not None  # noqa: S101 - narrowed by _require
    result = Added()
    seen: set[str] = set()
    with transaction.atomic():
        for raw in split_identifiers(text)[:MAX_CHANNELS_PER_REQUEST]:
            try:
                norm = normalize_channel(raw)
            except IdentifierError as error:
                result.invalid.append((raw[:200], error.code))
                continue
            if norm.lookup_key in seen:
                result.duplicates += 1
                continue
            seen.add(norm.lookup_key)
            existing = _existing(norm)
            if existing is not None:
                result.duplicates += 1
                if not existing.is_selected:
                    existing.is_selected = True
                    existing.save(update_fields=["is_selected"])
                continue
            result.added.append(
                AdChannel.objects.create(
                    input_identifier=raw[:255],
                    lookup_key=norm.lookup_key,
                    username=norm.username or "",
                    created_by=actor.user,
                )
            )
        if result.added:
            audit.record(
                actor=actor,
                action="adsearch.channels_added",
                entity_type="adsearch",
                entity_id="channels",
                metadata={"count": len(result.added)},
            )
    return result


def _channel(channel_id: UUID) -> AdChannel:
    channel = AdChannel.objects.select_for_update().filter(pk=channel_id).first()
    if channel is None:
        raise DomainError("ad_channel_not_found", "No such channel in the section.")
    return channel


def remove_channel(*, actor: Actor, channel_id: UUID) -> None:
    """Take the channel out of the section, with its known days."""
    _require(actor)
    with transaction.atomic():
        channel = _channel(channel_id)
        audit.record(
            actor=actor,
            action="adsearch.channel_removed",
            entity_type="adsearch_channel",
            entity_id=str(channel.pk),
            metadata={"channel": channel.lookup_key},
        )
        channel.delete()


def select_channel(*, actor: Actor, channel_id: UUID, selected: bool) -> AdChannel:
    """Whether the next search takes the channel. A working mark, not audited."""
    _require(actor)
    with transaction.atomic():
        channel = _channel(channel_id)
        if channel.is_selected != selected:
            channel.is_selected = selected
            channel.save(update_fields=["is_selected"])
    return channel


def add_dates(
    *, actor: Actor, channel_id: UUID, days: list[date], source: str = AdKnownDate.Source.MANUAL
) -> AdChannel:
    """Add days on which an advertisement is known to have been published."""
    _require(actor)
    if not days or len(days) > MAX_DATES_PER_REQUEST:
        raise DomainError("invalid_ad_dates", "Give between 1 and 366 days.")
    today = _today()
    if any(day < EARLIEST_DAY or day > today for day in days):
        raise DomainError("invalid_ad_dates", "A day must not be in the future.")
    with transaction.atomic():
        channel = _channel(channel_id)
        known = set(channel.known_dates.values_list("day", flat=True))
        new = sorted(set(days) - known)
        AdKnownDate.objects.bulk_create(
            AdKnownDate(channel=channel, day=day, source=source) for day in new
        )
        if new:
            audit.record(
                actor=actor,
                action="adsearch.dates_added",
                entity_type="adsearch_channel",
                entity_id=str(channel.pk),
                metadata={"count": len(new)},
            )
    return channel


def remove_date(*, actor: Actor, channel_id: UUID, day: date) -> AdChannel:
    _require(actor)
    with transaction.atomic():
        channel = _channel(channel_id)
        deleted, _ = AdKnownDate.objects.filter(channel=channel, day=day).delete()
        if not deleted:
            raise DomainError("ad_date_not_found", "This day is not listed for the channel.")
        audit.record(
            actor=actor,
            action="adsearch.date_removed",
            entity_type="adsearch_channel",
            entity_id=str(channel.pk),
            metadata={"day": day.isoformat()},
        )
    return channel
