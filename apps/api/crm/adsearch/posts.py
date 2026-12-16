"""Logical posts: a single message or a Telegram media group (album) treated as one publication."""

from dataclasses import dataclass, field
from datetime import datetime

from crm.adsearch.classifier import PostContent
from crm.adsearch.gateway import PostMessage


@dataclass
class LogicalPost:
    messages: list[PostMessage] = field(default_factory=list)

    @property
    def primary_id(self) -> int:
        return min(m.id for m in self.messages)

    @property
    def message_ids(self) -> list[int]:
        return sorted(m.id for m in self.messages)

    @property
    def grouped_id(self) -> int | None:
        return self.messages[0].grouped_id

    @property
    def published_at(self) -> datetime:
        return min(m.date for m in self.messages)

    @property
    def text(self) -> str:
        parts = [
            m.text.strip()
            for m in sorted(self.messages, key=lambda m: m.id)
            if m.text and m.text.strip()
        ]
        return "\n\n".join(dict.fromkeys(parts))

    @property
    def views(self) -> int | None:
        vals = [m.views for m in self.messages if m.views is not None]
        return max(vals) if vals else None

    @property
    def has_image(self) -> bool:
        return any(m.media_type == "photo" for m in self.messages)

    @property
    def has_video(self) -> bool:
        return any(m.media_type == "video" for m in self.messages)

    @property
    def media_type(self) -> str | None:
        if len(self.messages) > 1:
            return "album"
        return self.messages[0].media_type

    def content(self, channel_username: str | None, extra_text: str = "") -> PostContent:
        links: list[str] = []
        buttons: list[tuple[str, str]] = []
        for m in self.messages:
            links.extend(m.links)
            buttons.extend(m.buttons)
        return PostContent(
            text=self.text,
            links=list(dict.fromkeys(links)),
            buttons=buttons,
            channel_username=channel_username,
            extra_text=extra_text,
        )


class PostGrouper:
    """Streams messages (newest first) into logical posts without holding the history in memory.

    Album parts arrive consecutively and share grouped_id; a group is emitted only when the next
    message belongs to another post, so albums are never split across page boundaries.
    """

    def __init__(self) -> None:
        self._buffer: list[PostMessage] = []

    def push(self, msg: PostMessage) -> list[LogicalPost]:
        out: list[LogicalPost] = []
        if self._buffer and (
            msg.grouped_id is None or msg.grouped_id != self._buffer[0].grouped_id
        ):
            out.append(LogicalPost(self._buffer))
            self._buffer = []
        if msg.grouped_id is None:
            out.append(LogicalPost([msg]))
        else:
            self._buffer.append(msg)
        return out

    def flush(self) -> list[LogicalPost]:
        if not self._buffer:
            return []
        post = LogicalPost(self._buffer)
        self._buffer = []
        return [post]

    @property
    def pending(self) -> bool:
        return bool(self._buffer)

    def resume_after(self) -> int:
        """Where reading must go on from so that the unfinished album is read whole."""
        return max(message.id for message in self._buffer) + 1
