"""How «Поиск рекламы» talks to Telegram (D069): the types and the errors,
independent of the library behind them.

`get_gateway()` returns the reader named by `settings.ADSEARCH_GATEWAY`. The real
one (`telethon_gateway.TelethonGateway`) works as a separate Telegram account and
is used only by the worker; tests use `fake.FakeAdGateway`.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, cast

from django.conf import settings
from django.utils.module_loading import import_string


@dataclass(frozen=True, slots=True)
class ChannelRef:
    telegram_channel_id: int | None
    username: str | None


@dataclass(slots=True)
class ChannelInfo:
    telegram_channel_id: int
    username: str | None
    title: str
    is_public: bool


@dataclass(slots=True)
class PostMessage:
    id: int
    # The original publication time, timezone-aware UTC.
    date: datetime
    text: str = ""
    grouped_id: int | None = None
    views: int | None = None
    # photo / video / document / other / None
    media_type: str | None = None
    links: list[str] = field(default_factory=list)
    # (button text, url)
    buttons: list[tuple[str, str]] = field(default_factory=list)
    is_service: bool = False


class GatewayError(Exception):
    code = "check_error"


class RateLimitedError(GatewayError):
    """Telegram's FloodWait: nothing may be sent for `seconds`."""

    code = "flood_wait"

    def __init__(self, seconds: int) -> None:
        super().__init__(f"flood wait {seconds}s")
        self.seconds = int(seconds)


class ChannelNotFoundError(GatewayError):
    code = "not_found"


class AccessDeniedError(GatewayError):
    code = "access_error"


class TemporaryError(GatewayError):
    code = "check_error"


class SessionInvalidError(GatewayError):
    """The account's session is revoked or was never authorised."""

    code = "session_invalid"


class NotConfiguredError(GatewayError):
    """The Telegram account is not set up on the server."""

    code = "not_configured"


class AdGateway(Protocol):
    def open(self) -> None:
        """Connect. Raises NotConfiguredError or SessionInvalidError."""
        ...

    def close(self) -> None: ...

    def resolve_channel(self, identifier: str) -> ChannelInfo: ...

    def fetch_page(
        self,
        channel: ChannelRef,
        *,
        offset_date: datetime | None = None,
        offset_id: int = 0,
        limit: int = 100,
    ) -> list[PostMessage]:
        """Messages older than offset_date / offset_id (both exclusive), newest first."""
        ...

    def get_messages(
        self, channel: ChannelRef, ids: list[int]
    ) -> dict[int, PostMessage | None]: ...


def is_configured() -> bool:
    return bool(
        settings.ADSEARCH_TELEGRAM_API_ID
        and settings.ADSEARCH_TELEGRAM_API_HASH
        and settings.ADSEARCH_TELEGRAM_SESSION
    )


def get_gateway() -> AdGateway:
    return cast(AdGateway, import_string(settings.ADSEARCH_GATEWAY)())
