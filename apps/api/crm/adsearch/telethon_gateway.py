"""The real reader of Telegram for «Поиск рекламы» (D069): a separate working
user account, through Telethon (MTProto).

Used only by the worker. The session is a secret from the environment
(`ADSEARCH_TELEGRAM_SESSION`) and is never written to disk, to the database or
to a log. Requests go one at a time with a pause between them; Telegram's
FloodWait is never slept through silently — it is recorded and reported. The
account joins nothing, follows no link and starts no bot.

Carried over from the gateway of the Ads Parser Mini App. NOT verified against
the real Telegram in the development environment (no account there).
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from django.conf import settings
from telethon import TelegramClient, errors, types  # type: ignore[import-untyped]
from telethon.sessions import StringSession  # type: ignore[import-untyped]
from telethon.tl.types import PeerChannel  # type: ignore[import-untyped]

from crm.adsearch import flood
from crm.adsearch import gateway as base
from crm.adsearch.gateway import (
    AccessDeniedError,
    ChannelInfo,
    ChannelNotFoundError,
    ChannelRef,
    NotConfiguredError,
    PostMessage,
    RateLimitedError,
    SessionInvalidError,
    TemporaryError,
)

logger = logging.getLogger(__name__)

_SESSION_ERRORS = (
    errors.AuthKeyUnregisteredError,
    errors.AuthKeyInvalidError,
    errors.SessionRevokedError,
    errors.SessionExpiredError,
    errors.UserDeactivatedError,
    errors.UserDeactivatedBanError,
    errors.AuthKeyDuplicatedError,
    errors.UnauthorizedError,
)
_ACCESS_ERRORS = (
    errors.ChannelPrivateError,
    errors.ChannelInvalidError,
    errors.ChatAdminRequiredError,
    errors.ChannelBannedError,
    errors.ChatForbiddenError,
    errors.UserBannedInChannelError,
)
_NOT_FOUND_ERRORS = (
    errors.UsernameNotOccupiedError,
    errors.UsernameInvalidError,
    errors.PeerIdInvalidError,
    errors.ChannelPublicGroupNaError,
)
_TEMPORARY_ERRORS = (
    ConnectionError,
    OSError,
    asyncio.TimeoutError,
    errors.ServerError,
    errors.TimedOutError,
    errors.RpcCallFailError,
    errors.RpcMcgetFailError,
)
ATTEMPTS = 3


class TelethonGateway:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._client: Any = None
        self._entities: dict[ChannelRef, Any] = {}
        self._last_request = 0.0

    # ------------------------------------------------------------------ connection
    def _run(self, work: Awaitable[Any]) -> Any:
        assert self._loop is not None  # noqa: S101 - open() made it
        return self._loop.run_until_complete(work)

    def open(self) -> None:
        if not base.is_configured():
            raise NotConfiguredError("the Telegram account is not set up")
        try:
            session = StringSession(settings.ADSEARCH_TELEGRAM_SESSION)
        except ValueError as error:
            raise NotConfiguredError("the session text is not valid") from error
        self._loop = asyncio.new_event_loop()

        async def connect() -> bool:
            self._client = TelegramClient(
                session,
                settings.ADSEARCH_TELEGRAM_API_ID,
                settings.ADSEARCH_TELEGRAM_API_HASH,
                # Never sleep through a FloodWait silently: it is recorded and shown.
                flood_sleep_threshold=0,
                request_retries=2,
                connection_retries=5,
                retry_delay=2,
                auto_reconnect=True,
                device_model="Judio CRM",
                app_version="1",
            )
            await self._client.connect()
            return bool(await self._client.is_user_authorized())

        try:
            authorized = self._run(connect())
        except _SESSION_ERRORS as error:
            self.close()
            raise SessionInvalidError(type(error).__name__) from error
        except _TEMPORARY_ERRORS as error:
            self.close()
            raise TemporaryError(type(error).__name__) from error
        if not authorized:
            self.close()
            raise SessionInvalidError("not authorised")

    def close(self) -> None:
        if self._loop is None:
            return
        try:
            if self._client is not None:
                self._run(self._client.disconnect())
        except Exception:
            logger.warning("Could not disconnect from Telegram cleanly")
        finally:
            self._loop.close()
            self._loop, self._client, self._entities = None, None, {}

    # ------------------------------------------------------------------ one request
    def _call(self, make: Callable[[], Awaitable[Any]]) -> Any:
        for attempt in range(1, ATTEMPTS + 1):
            left = flood.remaining()
            if left:
                raise RateLimitedError(left)
            wait = settings.ADSEARCH_REQUEST_INTERVAL_SECONDS - (
                time.monotonic() - self._last_request
            )
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            try:
                return self._run(make())
            except errors.FloodWaitError as error:
                flood.block(error.seconds)
                raise RateLimitedError(error.seconds) from error
            except _SESSION_ERRORS as error:
                logger.error("The Telegram session is not valid: %s", type(error).__name__)
                raise SessionInvalidError(type(error).__name__) from error
            except _ACCESS_ERRORS as error:
                raise AccessDeniedError(type(error).__name__) from error
            except _NOT_FOUND_ERRORS as error:
                raise ChannelNotFoundError(type(error).__name__) from error
            except _TEMPORARY_ERRORS as error:
                if attempt == ATTEMPTS:
                    raise TemporaryError(type(error).__name__) from error
                time.sleep(2 * attempt)
            except errors.RPCError as error:
                raise TemporaryError(type(error).__name__) from error
        raise TemporaryError("no attempt left")

    # ------------------------------------------------------------------ channels
    def resolve_channel(self, identifier: str) -> ChannelInfo:
        async def by_id() -> Any:
            # A channel given by its number is known only if the account already
            # is in it; such a channel is private and is refused by the search.
            try:
                return await self._client.get_entity(PeerChannel(int(identifier[3:])))
            except ValueError as error:
                raise errors.ChannelPrivateError(request=None) from error

        async def by_username() -> Any:
            try:
                return await self._client.get_entity(identifier)
            except ValueError as error:  # "No user has ... as username"
                raise errors.UsernameNotOccupiedError(request=None) from error

        entity = self._call(by_id if identifier.startswith("id:") else by_username)
        if not isinstance(entity, types.Channel):
            raise ChannelNotFoundError("not a channel")
        username = entity.username or next(
            (one.username for one in (entity.usernames or []) if one.active), None
        )
        if not username and getattr(entity, "left", False):
            raise AccessDeniedError("not a member")
        return ChannelInfo(
            telegram_channel_id=entity.id,
            username=username,
            title=entity.title or "",
            is_public=bool(username),
        )

    async def _entity(self, ref: ChannelRef) -> Any:
        if ref in self._entities:
            return self._entities[ref]
        entity = None
        if ref.telegram_channel_id:
            try:
                entity = await self._client.get_input_entity(PeerChannel(ref.telegram_channel_id))
            except ValueError:
                entity = None
        if entity is None:
            if not ref.username:
                raise errors.ChannelPrivateError(request=None)
            try:
                entity = await self._client.get_input_entity(ref.username)
            except ValueError as error:
                raise errors.UsernameNotOccupiedError(request=None) from error
        self._entities[ref] = entity
        return entity

    # ------------------------------------------------------------------ messages
    def fetch_page(
        self,
        channel: ChannelRef,
        *,
        offset_date: datetime | None = None,
        offset_id: int = 0,
        limit: int = 100,
    ) -> list[PostMessage]:
        async def read() -> list[PostMessage]:
            entity = await self._entity(channel)
            found = []
            # Newest first; offset_date / offset_id are exclusive upper bounds.
            async for message in self._client.iter_messages(
                entity,
                limit=limit,
                offset_date=None if offset_id else offset_date,
                offset_id=offset_id,
                wait_time=0,
            ):
                found.append(convert_message(message))
            return found

        result: list[PostMessage] = self._call(read)
        return result

    def get_messages(self, channel: ChannelRef, ids: list[int]) -> dict[int, PostMessage | None]:
        async def read() -> dict[int, PostMessage | None]:
            entity = await self._entity(channel)
            found = await self._client.get_messages(entity, ids=ids)
            return {
                message_id: (
                    None
                    if message is None or isinstance(message, types.MessageEmpty)
                    else convert_message(message)
                )
                for message_id, message in zip(ids, found, strict=False)
            }

        result: dict[int, PostMessage | None] = self._call(read)
        return result


def convert_message(message: Any) -> PostMessage:
    """What the search needs of a Telegram message; nothing else leaves this module."""
    when = message.date if message.date.tzinfo else message.date.replace(tzinfo=UTC)
    if isinstance(message, types.MessageService) or getattr(message, "action", None) is not None:
        return PostMessage(id=message.id, date=when, is_service=True)
    links: list[str] = []
    try:
        for entity, inner in message.get_entities_text() or []:
            if isinstance(entity, types.MessageEntityTextUrl) and entity.url:
                links.append(entity.url)
            elif isinstance(entity, types.MessageEntityUrl) and inner:
                links.append(inner)
    except Exception:
        logger.debug("A message with entities that cannot be read")
    buttons: list[tuple[str, str]] = []
    markup = getattr(message, "reply_markup", None)
    if isinstance(markup, types.ReplyInlineMarkup):
        for row in markup.rows:
            for button in row.buttons:
                # The address sits on the button itself in older layers of the
                # Telegram schema and on its `type` in newer ones.
                url = getattr(button, "url", None) or getattr(
                    getattr(button, "type", None), "url", None
                )
                if url:
                    buttons.append((getattr(button, "text", "") or "", url))
    media_type = None
    if message.photo:
        media_type = "photo"
    elif message.video or message.gif:
        media_type = "video"
    elif message.document:
        media_type = "document"
    elif message.media and not isinstance(message.media, types.MessageMediaWebPage):
        media_type = "other"
    return PostMessage(
        id=message.id,
        date=when,
        text=message.message or "",
        grouped_id=message.grouped_id,
        views=message.views,
        media_type=media_type,
        links=links,
        buttons=buttons,
    )
