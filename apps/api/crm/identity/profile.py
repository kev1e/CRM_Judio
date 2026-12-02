"""An employee's own account (owner's request, D049): name, login, password and
picture, changed by the employee themselves — the administrator included.

Everything here acts on `actor.user` only; nobody changes somebody else's
account through these functions, so there is no permission to grant: being
signed in is the right. Changing the login or the password asks for the current
password again (a session left open on somebody's desk is not enough), and wrong
guesses are slowed down like wrong passwords at sign-in.
"""

import base64
import binascii
import io
from collections.abc import Iterator
from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone

from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.files.storage import ObjectNotFoundError, get_storage
from crm.identity import services, throttling
from crm.identity.models import LoginChallenge, LoginChallengeStatus, Session, ThrottleKind, User
from crm.identity.services import MAX_PASSWORD_LENGTH
from crm.identity.throttling import Subject

DISPLAY_NAME_MAX_LENGTH = 150
# The browser shrinks the picture to a small square before sending it; this is
# only the ceiling for what the server accepts.
AVATAR_MAX_BYTES = 300 * 1024
_SIGNATURES = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}


class ThrottledError(DomainError):
    def __init__(self, retry_after: int) -> None:
        super().__init__("throttled", "Too many wrong passwords. Try again later.")
        self.retry_after = retry_after


def _self(actor: Actor) -> User:
    if actor.user is None or not actor.user.is_active:
        raise PermissionDeniedError()
    return actor.user


def _confirm_password(user: User, current_password: str | None) -> None:
    """The person at the keyboard must know the password, not only hold the session."""
    subject = Subject(ThrottleKind.PASSWORD_CHECK, str(user.pk))
    if wait := throttling.retry_after([subject]):
        raise ThrottledError(wait)
    raw = current_password or ""
    if len(raw) > MAX_PASSWORD_LENGTH or not user.check_password(raw):
        throttling.register_failure([subject])
        audit.record(
            actor=Actor.for_user(user),
            action="profile.password_check_failed",
            entity_type="user",
            entity_id=str(user.pk),
        )
        raise DomainError("wrong_password", "The current password is not right.")
    throttling.reset([subject])


def update(
    *,
    actor: Actor,
    display_name: str | None = None,
    crm_login: str | None = None,
    current_password: str | None = None,
) -> User:
    """Change one's own name and/or login. A new login needs the current password."""
    user = _self(actor)
    name = None if display_name is None else " ".join(display_name.split())
    if name is not None and not 0 < len(name) <= DISPLAY_NAME_MAX_LENGTH:
        raise DomainError(
            "invalid_display_name",
            f"The name must not be empty and takes up to {DISPLAY_NAME_MAX_LENGTH} characters.",
        )
    login = None if crm_login is None else services.normalize_login(crm_login)
    if login is not None and login.startswith("deleted-"):
        raise DomainError("invalid_login", "This login is reserved.")
    if login is not None and login != user.crm_login:
        _confirm_password(user, current_password)
    try:
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            changes: dict[str, dict[str, str]] = {}
            if name is not None and name != locked.display_name:
                changes["display_name"] = {"before": locked.display_name, "after": name}
                locked.display_name = name
            if login is not None and login != locked.crm_login:
                changes["crm_login"] = {"before": locked.crm_login, "after": login}
                locked.crm_login = login
            if changes:
                locked.save(update_fields=["display_name", "crm_login", "updated_at"])
                audit.record(
                    actor=actor,
                    action="profile.updated",
                    entity_type="user",
                    entity_id=str(locked.pk),
                    metadata=changes,
                )
    except IntegrityError as error:
        raise DomainError("login_taken", "This login is already in use.") from error
    return locked


def change_password(
    *, actor: Actor, session: Session, current_password: str, new_password: str
) -> None:
    """Replace one's own password. The session it was done in stays; every other
    session of the account ends and waiting sign-ins are cancelled."""
    user = _self(actor)
    _confirm_password(user, current_password)
    services.check_password_policy(new_password, user)
    if user.check_password(new_password):
        raise DomainError("invalid_password", "The new password must differ from the current one.")
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        locked.set_password(new_password)
        locked.save(update_fields=["password", "updated_at"])
        ended = (
            Session.objects.filter(user_id=locked.pk, revoked_at__isnull=True)
            .exclude(pk=session.pk)
            .update(revoked_at=timezone.now(), revoked_reason="password_changed")
        )
        cancelled = LoginChallenge.objects.filter(
            user_id=locked.pk,
            status__in=[LoginChallengeStatus.PENDING, LoginChallengeStatus.APPROVED],
        ).update(status=LoginChallengeStatus.CANCELLED)
        audit.record(
            actor=actor,
            action="user.password_changed",
            entity_type="user",
            entity_id=str(locked.pk),
            metadata={"by": "self", "other_sessions_ended": ended, "sign_ins_cancelled": cancelled},
        )
    user.password = locked.password


# --- Picture ----------------------------------------------------------------


def _decode(image_base64: str) -> tuple[bytes, str]:
    try:
        data = base64.b64decode(image_base64, validate=True)
    except (binascii.Error, ValueError) as error:
        raise DomainError("invalid_avatar", "The picture could not be read.") from error
    if not data or len(data) > AVATAR_MAX_BYTES:
        raise DomainError("invalid_avatar", "The picture is too large.")
    for content_type, signature in _SIGNATURES.items():
        if data.startswith(signature):
            return data, content_type
    raise DomainError("invalid_avatar", "The picture must be a PNG or a JPEG.")


def set_avatar(*, actor: Actor, image_base64: str) -> User:
    """Replace one's own picture. The bytes are checked to be a PNG or a JPEG;
    they are served back only as that type and never rendered as a page."""
    user = _self(actor)
    data, content_type = _decode(image_base64)
    storage = get_storage()
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        previous = locked.avatar_key
        locked.avatar_version += 1
        locked.avatar_key = f"avatars/{locked.pk.hex}-{locked.avatar_version}"
        locked.avatar_content_type = content_type
        storage.save(locked.avatar_key, io.BytesIO(data), content_type=content_type)
        locked.save(
            update_fields=["avatar_key", "avatar_content_type", "avatar_version", "updated_at"]
        )
        audit.record(
            actor=actor,
            action="profile.avatar_changed",
            entity_type="user",
            entity_id=str(locked.pk),
            metadata={"bytes": len(data), "content_type": content_type},
        )
        if previous:
            transaction.on_commit(lambda: storage.delete(previous))
    return locked


def remove_avatar(*, actor: Actor) -> User:
    user = _self(actor)
    storage = get_storage()
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        previous = locked.avatar_key
        if previous:
            locked.avatar_key = ""
            locked.avatar_content_type = ""
            locked.avatar_version += 1
            locked.save(
                update_fields=["avatar_key", "avatar_content_type", "avatar_version", "updated_at"]
            )
            audit.record(
                actor=actor,
                action="profile.avatar_removed",
                entity_type="user",
                entity_id=str(locked.pk),
            )
            transaction.on_commit(lambda: storage.delete(previous))
    return locked


def avatars(*, actor: Actor) -> dict[UUID, int]:
    """Who has a picture, and which version: any signed-in employee may know —
    the same people whose names the company structure already shows (D044)."""
    _self(actor)
    rows = User.objects.filter(deleted_at__isnull=True).exclude(avatar_key="")
    return dict(rows.values_list("pk", "avatar_version"))


def open_avatar(*, actor: Actor, user_id: UUID) -> tuple[Iterator[bytes], str]:
    """Somebody's picture, for any signed-in employee."""
    _self(actor)
    owner = User.objects.filter(pk=user_id, deleted_at__isnull=True).exclude(avatar_key="").first()
    if owner is None:
        raise DomainError("avatar_not_found", "No picture.")
    try:
        return get_storage().open(owner.avatar_key), owner.avatar_content_type
    except ObjectNotFoundError as error:
        raise DomainError("avatar_not_found", "No picture.") from error
