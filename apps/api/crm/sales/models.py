from django.db import models
from django.db.models import Q


class Sale(models.Model):
    """One sale copied from the company's Google spreadsheet (D062).

    The spreadsheet stays the source of truth: nothing here is edited in the
    CRM, and every synchronisation replaces all rows with what the sheet says.
    """

    id = models.BigAutoField(primary_key=True)
    channel = models.CharField(max_length=200)
    day = models.DateField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    # As written in the sheet, upper-cased ("ОПЛАЧЕНО", "ДОЛГ", …).
    status = models.CharField(max_length=50, blank=True)
    is_debt = models.BooleanField()
    is_paid = models.BooleanField()
    # Who bought: the agency or, for a direct sale, the contact.
    buyer = models.CharField(max_length=200)

    class Meta:
        db_table = "sales_sale"
        indexes = [
            models.Index(fields=["day"], name="sales_sale_day"),
            models.Index(fields=["is_debt"], name="sales_sale_debt", condition=Q(is_debt=True)),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(is_debt=True, is_paid=True), name="sales_sale_debt_or_paid"
            ),
        ]

    def __str__(self) -> str:
        return f"sale:{self.pk}"


class SalesSync(models.Model):
    """The outcome of the last attempts to read the spreadsheet: one row."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    # The last successful reading; the data on the screen is of this moment.
    synced_at = models.DateTimeField(null=True, blank=True)
    attempted_at = models.DateTimeField(null=True, blank=True)
    # Empty after a success; otherwise a short code of what went wrong.
    error = models.CharField(max_length=50, blank=True)
    rows = models.PositiveIntegerField(default=0)
    # Lines of the sheet without a readable date, amount or channel.
    skipped = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "sales_sync"
        constraints = [models.CheckConstraint(condition=Q(id=1), name="sales_sync_single_row")]

    def __str__(self) -> str:
        return "sales-sync"
