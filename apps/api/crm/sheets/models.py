from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower, Now

from crm.common.ids import new_id


class Sheet(models.Model):
    """A Google spreadsheet listed in the «Таблицы» section (owner's request,
    D060): a name and a link. The CRM stores no cell of it — who may open the
    spreadsheet itself is decided by Google."""

    id = models.UUIDField(primary_key=True, default=new_id, editable=False)
    name = models.CharField(max_length=150)
    url = models.URLField(max_length=500)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "sheets_sheet"
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="sheets_sheet_name_unique"),
            models.CheckConstraint(condition=~Q(name=""), name="sheets_sheet_name_not_empty"),
            models.CheckConstraint(
                condition=Q(url__startswith="https://docs.google.com/spreadsheets/d/"),
                name="sheets_sheet_google_only",
            ),
        ]

    def __str__(self) -> str:
        return f"sheet:{self.pk}"
