"""Signing in inside the Telegram Mini App (owner's decision, D063).

The CRM opened from the bot receives "init data" from Telegram: who opened it,
when, and a signature made with the bot's token. A valid, fresh signature for a
Telegram account that is bound to an active CRM account opens a session at once —
no password and no approval prompt: opening the Mini App from one's own Telegram
is the proof that the approval prompt used to ask for.

Nothing but the signature is trusted: not the user name, not what the page says
about itself. The browser sign-in (login, password, approval) is unchanged.
"""

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError
from crm.identity import throttling
from crm.identity.auth import AUTH_ACTOR, ThrottledError, _clean_user_agent
from crm.identity.models import Session, ThrottleKind, User
from crm.identity.sessions import SESSION_IDLE_LIFETIME, hash_token
from crm.identity.throttling import Subject

# PROVISIONAL (D063): how old the launch data may be. Telegram issues it anew
# every time the Mini App is opened.
INIT_DATA_MAX_AGE = timedelta(minutes=10)
_CLOCK_SKEW = timedelta(minutes=1)
_MAX_LENGTH = 4096


class InvalidInitDataError(DomainError):
    def __init__(self) -> None:
        super().__init__("invalid_init_data", "The Telegram launch data is not valid.")


class MiniAppNotBoundError(DomainError):
    def __init__(self) -> None:
        super().__init__(
            "telegram_not_bound", "This Telegram account is not bound to an active CRM account."
        )


@dataclass(frozen=True, slots=True)
class MiniAppLogin:
    session: Session
    # Only for a session opened by this call; None when the caller's own live
    # session was kept.
    session_key: str | None

    def __repr__(self) -> str:
        return f"MiniAppLogin(session={self.session.pk})"


def telegram_user_id(init_data: str, *, now: datetime | None = None) -> int | None:
    """The Telegram account the launch data was signed for; None when the data
    is malformed, not signed with this bot's token, or too old."""
    token: str = settings.TELEGRAM_BOT_TOKEN
    if not token or not init_data or len(init_data) > _MAX_LENGTH:
        return None
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    fields = dict(pairs)
    if len(fields) != len(pairs):
        return None  # a repeated field: which one was signed?
    signature = fields.pop("hash", "")
    check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return None

    now = now or timezone.now()
    try:
        issued = datetime.fromtimestamp(int(fields.get("auth_date", "")), tz=UTC)
        user = json.loads(fields.get("user", ""))
    except ValueError, OverflowError, OSError:
        return None
    if not -_CLOCK_SKEW <= now - issued <= INIT_DATA_MAX_AGE:
        return None
    if not isinstance(user, dict) or user.get("is_bot") is True:
        return None
    user_id = user.get("id")
    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
        return None
    return user_id


def sign_in(
    *,
    init_data: str,
    current: Session | None,
    ip_address: str | None,
    user_agent: str | None,
) -> MiniAppLogin:
    """Open a session for the Telegram account that opened the Mini App.

    `current` is the live session the request already carries, if any: when it
    belongs to the same person it is kept, so that opening the Mini App again
    does not pile sessions up. A session of somebody else (another Telegram
    account on the same phone) is never reused.
    """
    source = [Subject(ThrottleKind.SOURCE, ip_address or "unknown")]
    if wait := throttling.retry_after(source):
        raise ThrottledError(wait)

    now = timezone.now()
    telegram_id = telegram_user_id(init_data, now=now)
    if telegram_id is None:
        throttling.register_failure(source)
        audit.record(
            actor=AUTH_ACTOR,
            action="auth.login_failed",
            entity_type="source",
            entity_id=ip_address or "unknown",
            metadata={"reason": "mini_app_invalid", "ip_address": ip_address},
        )
        raise InvalidInitDataError()

    with transaction.atomic():
        login = _open(telegram_id, current, ip_address, user_agent, now)
    if login is None:
        # Telegram vouches for the caller, so this is not a guess at a password:
        # it is not counted as a failure, only recorded (outside the transaction
        # above, so the record stays).
        audit.record(
            actor=AUTH_ACTOR,
            action="auth.login_failed",
            entity_type="source",
            entity_id=ip_address or "unknown",
            metadata={"reason": "mini_app_not_bound", "ip_address": ip_address},
        )
        raise MiniAppNotBoundError()
    return login


def _open(
    telegram_id: int,
    current: Session | None,
    ip_address: str | None,
    user_agent: str | None,
    now: datetime,
) -> MiniAppLogin | None:
    """The session for the active account bound to this Telegram account; None
    when there is no such account. Runs inside the caller's transaction."""
    user = (
        User.objects.select_for_update()
        .filter(telegram_user_id=telegram_id, is_active=True)
        .first()
    )
    if user is None:
        return None
    if current is not None and current.user_id == user.pk:
        return MiniAppLogin(session=current, session_key=None)

    session_key = secrets.token_urlsafe(32)
    session = Session.objects.create(
        user=user,
        challenge=None,
        token_hash=hash_token(session_key),
        permissions_version=user.permissions_version,
        ip_address=ip_address,
        user_agent=_clean_user_agent(user_agent),
        created_at=now,
        expires_at=now + SESSION_IDLE_LIFETIME,
    )
    user.last_login = now
    user.save(update_fields=["last_login"])
    audit.record(
        actor=Actor.for_user(user),
        action="auth.login_succeeded",
        entity_type="user",
        entity_id=str(user.pk),
        metadata={
            "method": "telegram_mini_app",
            "session_id": str(session.pk),
            "ip_address": ip_address,
            "expires_at": session.expires_at.isoformat(),
        },
    )
    return MiniAppLogin(session=session, session_key=session_key)
