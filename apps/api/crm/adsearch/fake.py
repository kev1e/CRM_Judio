"""An in-memory Telegram for tests and local runs: channels with made-up posts
and programmable failures."""

from collections.abc import Callable
from datetime import datetime
from typing import ClassVar

from crm.adsearch import flood
from crm.adsearch.gateway import (
    ChannelInfo,
    ChannelNotFoundError,
    ChannelRef,
    PostMessage,
    RateLimitedError,
)


class FakeAdGateway:
    channels: ClassVar[dict[str, ChannelInfo]] = {}
    posts: ClassVar[dict[int, list[PostMessage]]] = {}
    fetch_calls: ClassVar[list[dict[str, object]]] = []
    get_calls: ClassVar[list[list[int]]] = []
    resolve_calls: ClassVar[list[str]] = []
    fail_fetch: ClassVar[dict[int, Exception]] = {}
    fail_get: ClassVar[dict[int, Exception]] = {}
    fail_open: ClassVar[Exception | None] = None
    # After this many page reads Telegram asks to wait `flood_seconds`.
    flood_after_fetches: ClassVar[int | None] = None
    flood_seconds: ClassVar[int] = 1
    # Called before every page read, with its number.
    on_fetch: ClassVar[Callable[[int], None] | None] = None

    @classmethod
    def clear(cls) -> None:
        cls.channels = {}
        cls.posts = {}
        cls.fetch_calls = []
        cls.get_calls = []
        cls.resolve_calls = []
        cls.fail_fetch = {}
        cls.fail_get = {}
        cls.fail_open = None
        cls.flood_after_fetches = None
        cls.flood_seconds = 1
        cls.on_fetch = None

    @classmethod
    def add_channel(
        cls, username: str | None, channel_id: int, title: str = "", *, public: bool = True
    ) -> None:
        info = ChannelInfo(
            channel_id, username if public else None, title or username or str(channel_id), public
        )
        if username:
            cls.channels[username.lower()] = info
        cls.channels[f"id:{channel_id}"] = info
        cls.posts.setdefault(channel_id, [])

    @classmethod
    def add_post(
        cls, channel_id: int, message_id: int, date: datetime, text: str = "", **more: object
    ) -> PostMessage:
        message = PostMessage(id=message_id, date=date, text=text, **more)  # type: ignore[arg-type]
        cls.posts[channel_id].append(message)
        return message

    @classmethod
    def delete_post(cls, channel_id: int, message_id: int) -> None:
        cls.posts[channel_id] = [m for m in cls.posts[channel_id] if m.id != message_id]

    def open(self) -> None:
        if FakeAdGateway.fail_open is not None:
            raise FakeAdGateway.fail_open

    def close(self) -> None:
        return None

    @staticmethod
    def _check() -> None:
        left = flood.remaining()
        if left:
            raise RateLimitedError(left)

    def resolve_channel(self, identifier: str) -> ChannelInfo:
        self._check()
        FakeAdGateway.resolve_calls.append(identifier)
        info = FakeAdGateway.channels.get(identifier.lower())
        if info is None:
            raise ChannelNotFoundError("not found")
        return info

    def fetch_page(
        self,
        channel: ChannelRef,
        *,
        offset_date: datetime | None = None,
        offset_id: int = 0,
        limit: int = 100,
    ) -> list[PostMessage]:
        self._check()
        cls = FakeAdGateway
        channel_id = channel.telegram_channel_id or 0
        cls.fetch_calls.append(
            {"channel": channel_id, "offset_date": offset_date, "offset_id": offset_id}
        )
        number = len(cls.fetch_calls)
        if cls.on_fetch is not None:
            cls.on_fetch(number)
        if cls.flood_after_fetches is not None and number > cls.flood_after_fetches:
            cls.flood_after_fetches = None
            flood.block(cls.flood_seconds)
            raise RateLimitedError(cls.flood_seconds)
        if channel_id in cls.fail_fetch:
            raise cls.fail_fetch[channel_id]
        messages = sorted(cls.posts.get(channel_id, []), key=lambda m: -m.id)
        if offset_id:
            messages = [m for m in messages if m.id < offset_id]
        elif offset_date is not None:
            messages = [m for m in messages if m.date < offset_date]
        return messages[:limit]

    def get_messages(self, channel: ChannelRef, ids: list[int]) -> dict[int, PostMessage | None]:
        self._check()
        cls = FakeAdGateway
        channel_id = channel.telegram_channel_id or 0
        cls.get_calls.append(list(ids))
        if channel_id in cls.fail_get:
            raise cls.fail_get[channel_id]
        by_id = {m.id: m for m in cls.posts.get(channel_id, [])}
        return {one: by_id.get(one) for one in ids}
