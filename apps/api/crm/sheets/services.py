"""The «Таблицы» section (owner's request, D060): Google spreadsheets listed
for the people who run the company.

* Who reads (`sheet.read`): department managers, whoever stands at the top of
  the company, the administrator. An ordinary employee does not see the section.
* Who adds (`sheet.manage`): the same people. Whoever added a table removes
  it; the administrator removes any.

Only a name and a link are kept. The link must lead to a Google spreadsheet —
nothing else can be put into the section. The CRM never reads the spreadsheet:
whoever opens it needs access to it in Google.
"""

import re
from urllib.parse import urlsplit
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from crm.access import services as access
from crm.audit import services as audit
from crm.common.actors import Actor
from crm.common.exceptions import DomainError, PermissionDeniedError
from crm.sheets.models import Sheet

READ = "sheet.read"
MANAGE = "sheet.manage"
URL_MAX_LENGTH = 500
_PATH = re.compile(r"^/spreadsheets/d/[A-Za-z0-9_-]{20,}(/[A-Za-z0-9_/-]*)?$")
_TAIL = re.compile(r"^[A-Za-z0-9_=&.-]*$")


def can_read(actor: Actor) -> bool:
    return bool(access.department_scope(actor, READ))


def can_manage(actor: Actor) -> bool:
    return bool(access.department_scope(actor, MANAGE))


def can_remove(actor: Actor, sheet: Sheet) -> bool:
    """One's own table, or any table for the administrator."""
    if actor.user is None or not can_manage(actor):
        return False
    return sheet.created_by_id == actor.user.pk or access.is_administrator(actor.user)


def visible(actor: Actor) -> QuerySet[Sheet]:
    if not can_read(actor):
        raise PermissionDeniedError()
    return Sheet.objects.select_related("created_by")


def clean_url(raw: str) -> str:
    """Only a link to a Google spreadsheet: https, the Google Docs host, the
    spreadsheet path. Anything else is refused, so the section cannot be used to
    show or link an arbitrary site."""
    url = raw.strip()
    parts = urlsplit(url)
    if (
        len(url) > URL_MAX_LENGTH
        or parts.scheme != "https"
        or parts.netloc != "docs.google.com"
        or not _PATH.match(parts.path)
        or not _TAIL.match(parts.query)
        or not _TAIL.match(parts.fragment)
    ):
        raise DomainError(
            "invalid_sheet_url",
            "The link must lead to a Google spreadsheet (https://docs.google.com/spreadsheets/d/…).",
        )
    return url


def add(*, actor: Actor, name: str, url: str) -> Sheet:
    if actor.user is None or not can_manage(actor):
        raise PermissionDeniedError()
    clean_name = " ".join(name.split())
    if not clean_name or len(clean_name) > 150:
        raise DomainError("invalid_sheet_name", "A table needs a name of up to 150 characters.")
    link = clean_url(url)
    try:
        with transaction.atomic():
            sheet = Sheet.objects.create(name=clean_name, url=link, created_by=actor.user)
            audit.record(
                actor=actor,
                action="sheet.added",
                entity_type="sheet",
                entity_id=str(sheet.pk),
                metadata={"name": clean_name},
            )
    except IntegrityError as error:
        raise DomainError("sheet_name_taken", "A table with this name already exists.") from error
    return sheet


def remove(*, actor: Actor, sheet_id: UUID) -> None:
    """Take the table out of the section. The spreadsheet itself is untouched."""
    if not can_manage(actor):
        raise PermissionDeniedError()
    with transaction.atomic():
        sheet = Sheet.objects.select_for_update().filter(pk=sheet_id).first()
        if sheet is None:
            raise DomainError("sheet_not_found", "No such table.")
        if not can_remove(actor, sheet):
            raise PermissionDeniedError()
        audit.record(
            actor=actor,
            action="sheet.removed",
            entity_type="sheet",
            entity_id=str(sheet.pk),
            metadata={"name": sheet.name},
        )
        sheet.delete()
