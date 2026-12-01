from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Now

from crm.common.ids import new_id


class Bonus(models.Model):
    """A bonus given to an employee: who, when and what for (owner's request,
    D045). A record for people to read — it pays nothing and opens no task."""

    id = models.UUIDField(primary_key=True, default=new_id, editable=False)
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bonuses"
    )
    awarded_on = models.DateField()
    reason = models.CharField(max_length=500)
    awarded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "bonuses_bonus"
        ordering = ["-awarded_on", "-created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=~Q(reason=""), name="bonuses_bonus_reason_not_empty"),
        ]
        indexes = [models.Index(fields=["employee", "-awarded_on"], name="bonuses_bonus_employee")]

    def __str__(self) -> str:
        return f"bonus:{self.pk}"
