"""Web sessions: issuing is done by `auth.complete_login`; this module checks and
revokes them. It depends only on the models and the audit log, so every other
identity service can call it.
"""

import hashlib
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from crm.audit import services as audit
from crm.common.actors import Actor
from crm.identity.models import LoginChallenge, LoginChallengeStatus, Session, User

# D057 (owner, 2026-12-09; replaces the 12 hours of Q13): a device stays signed
# in while it is used. A session ends after a day without a single request…
SESSION_IDLE_LIFETIME = timedelta(hours=24)
# …and in any case this long after the sign-in, however actively it is used.
SESSION_ABSOLUTE_LIFETIME = timedelta(days=30)
# How stale the stored expiry may get before a request moves it: one write per
# session in this time instead of one per request.
_PROLONG_STEP = timedelta(minutes=10)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def authenticate(raw_token: str) -> Session | None:
    """The live session for a browser token, or None.

    Runs on every authenticated request: expiry, revocation and the account's
    active state are read from the database each time, so they apply at once.
    Using a session moves its expiry a day ahead, never past the absolute
    maximum counted from the sign-in (D057).
    """
    if not raw_token or len(raw_token) > 128:
        return None
    now = timezone.now()
    session = (
        Session.objects.select_related("user")
        .filter(
            token_hash=hash_token(raw_token),
            revoked_at__isnull=True,
            expires_at__gt=now,
            user__is_active=True,
        )
        .first()
    )
    if session is None:
        return None
    wanted = min(now + SESSION_IDLE_LIFETIME, session.created_at + SESSION_ABSOLUTE_LIFETIME)
    if wanted - session.expires_at >= _PROLONG_STEP:
        # Only a session that is still live is prolonged: one revoked or expired
        # meanwhile stays so.
        Session.objects.filter(pk=session.pk, revoked_at__isnull=True, expires_at__gt=now).update(
            expires_at=wanted
        )
        session.expires_at = wanted
    return session


def revoke(*, actor: Actor, session: Session, reason: str) -> bool:
    """Revoke one session. Returns False if it was already revoked."""
    with transaction.atomic():
        changed = Session.objects.filter(pk=session.pk, revoked_at__isnull=True).update(
            revoked_at=timezone.now(), revoked_reason=reason
        )
        if changed:
            audit.record(
                actor=actor,
                action="session.revoked",
                entity_type="user",
                entity_id=str(session.user_id),
                metadata={"session_id": str(session.pk), "reason": reason},
            )
    return bool(changed)


def revoke_all_for_user(*, actor: Actor, user: User, reason: str) -> int:
    """Revoke every live session of the user and cancel login attempts that are
    still waiting. Must run inside the transaction that makes them invalid
    (password change, deactivation, Telegram re-binding)."""
    now = timezone.now()
    sessions = Session.objects.filter(user_id=user.pk, revoked_at__isnull=True).update(
        revoked_at=now, revoked_reason=reason
    )
    challenges = LoginChallenge.objects.filter(
        user_id=user.pk,
        status__in=[LoginChallengeStatus.PENDING, LoginChallengeStatus.APPROVED],
    ).update(status=LoginChallengeStatus.CANCELLED)
    if sessions or challenges:
        audit.record(
            actor=actor,
            action="session.revoked_all",
            entity_type="user",
            entity_id=str(user.pk),
            metadata={"reason": reason, "sessions": sessions, "challenges": challenges},
        )
    return sessions
