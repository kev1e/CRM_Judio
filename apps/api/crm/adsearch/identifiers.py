"""How a Telegram channel is written by a person, and the links to its posts.

Carried over from the company's Ads Parser Mini App (D069), unchanged in what
it accepts: a username, a t.me link, or a numeric channel id. Invitation links
are refused — the CRM never joins a channel.
"""

import re
from dataclasses import dataclass

USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")
_URL_RE = re.compile(r"(?i)^(?:https?://)?(?:www\.)?(?:t|telegram)\.me/(.+)$")
_NUMERIC_RE = re.compile(r"-?\d{5,20}")
_RESERVED = frozenset(
    {
        "joinchat",
        "addlist",
        "share",
        "proxy",
        "socks",
        "addstickers",
        "addemoji",
        "boost",
        "iv",
        "login",
    }
)
MAX_INPUT_LENGTH = 200


class IdentifierError(ValueError):
    """What was written is not a channel. `code` is stable; the screen words it."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class NormalizedChannel:
    # The lower-cased username, or "id:<channel id>".
    lookup_key: str
    username: str | None
    telegram_channel_id: int | None


def _from_numeric(value: int) -> NormalizedChannel:
    digits = str(abs(value))
    if value < 0 and digits.startswith("100") and len(digits) > 3:
        digits = digits[3:]  # the Bot API way of writing it: -100XXXXXXXXXX
    channel_id = int(digits)
    if channel_id <= 0:
        raise IdentifierError("invalid_format")
    return NormalizedChannel(f"id:{channel_id}", None, channel_id)


def normalize_channel(raw: str) -> NormalizedChannel:
    value = (raw or "").strip().strip(",;")
    if not value:
        raise IdentifierError("empty")
    if len(value) > MAX_INPUT_LENGTH:
        raise IdentifierError("invalid_format")
    if _NUMERIC_RE.fullmatch(value):
        return _from_numeric(int(value))
    match = _URL_RE.match(value)
    if match:
        path = match.group(1).split("?")[0].split("#")[0]
        parts = [part for part in path.split("/") if part]
        if not parts:
            raise IdentifierError("invalid_format")
        if parts[0].startswith("+") or parts[0].lower() == "joinchat":
            raise IdentifierError("invite_link")
        if parts[0].lower() == "s" and len(parts) > 1:
            parts = parts[1:]
        if parts[0].lower() == "c":
            if len(parts) > 1 and parts[1].isdigit():
                return _from_numeric(int(parts[1]))
            raise IdentifierError("invalid_format")
        value = parts[0]
        if value.lower() in _RESERVED:
            raise IdentifierError("invalid_format")
    value = value.lstrip("@")
    if not USERNAME_RE.match(value):
        raise IdentifierError("invalid_format")
    return NormalizedChannel(value.lower(), value, None)


def split_identifiers(text: str) -> list[str]:
    """A pasted list: one channel per line, or separated by commas, semicolons or spaces."""
    return [part for part in re.split(r"[\s,;]+", text) if part]


def post_url(username: str | None, telegram_channel_id: int | None, message_id: int) -> str:
    """A public channel: https://t.me/<username>/<id>; a private one: https://t.me/c/<id>/<id>."""
    if username and USERNAME_RE.match(username):
        return f"https://t.me/{username}/{int(message_id)}"
    return f"https://t.me/c/{int(telegram_channel_id or 0)}/{int(message_id)}"
