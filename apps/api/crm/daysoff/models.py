from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Now

from crm.common.ids import new_id


class DayOff(models.Model):
    """A day an employee marked as their day off in the monthly table (owner's
    request, D052). A mark for colleagues to read — it approves nothing."""

    id = models.UUIDField(primary_key=True, default=new_id, editable=False)
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="days_off"
    )
    day = models.DateField()
    # Who covers for the employee on that day, if anybody was named (D053).
    substitute = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "daysoff_day_off"
        ordering = ["day", "id"]
        constraints = [
            models.UniqueConstraint(fields=["employee", "day"], name="daysoff_day_off_unique"),
            models.CheckConstraint(
                condition=Q(substitute__isnull=True) | ~Q(substitute=F("employee")),
                name="daysoff_day_off_not_own_substitute",
            ),
        ]
        indexes = [models.Index(fields=["day"], name="daysoff_day_off_day")]

    def __str__(self) -> str:
        return f"day_off:{self.pk}"
