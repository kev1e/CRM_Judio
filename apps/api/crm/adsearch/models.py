from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Now

from crm.common.ids import new_id


class AccessStatus(models.TextChoices):
    PENDING = "pending"  # not looked up in Telegram yet
    OK = "ok"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"  # exists, but cannot be read
    FORBIDDEN = "forbidden"  # a private channel the CRM may not read
    TEMP_ERROR = "temp_error"


class AdChannel(models.Model):
    """A Telegram channel in the shared list of «Поиск рекламы» (D069).

    One list for everybody who has the section (owner's decision). What Telegram
    says about the channel — its id, title, whether it can be read — is filled in
    when the channel is looked up there.
    """

    id = models.UUIDField(primary_key=True, default=new_id, editable=False)
    # As the person wrote it.
    input_identifier = models.CharField(max_length=255)
    # The lower-cased username or "id:<channel id>": one channel, one row.
    lookup_key = models.CharField(max_length=255, unique=True)
    telegram_channel_id = models.BigIntegerField(null=True, blank=True, unique=True)
    username = models.CharField(max_length=64, blank=True)
    title = models.CharField(max_length=255, blank=True)
    is_public = models.BooleanField(null=True, blank=True)
    access_status = models.CharField(
        max_length=16, choices=AccessStatus.choices, default=AccessStatus.PENDING
    )
    # Whether the next search takes this channel.
    is_selected = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "adsearch_channel"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=~Q(lookup_key=""), name="adsearch_channel_key_set"),
        ]

    def __str__(self) -> str:
        return f"ad-channel:{self.pk}"


class AdKnownDate(models.Model):
    """A day on which an advertisement is known to have been published in a channel."""

    class Source(models.TextChoices):
        MANUAL = "manual"
        IMPORT = "import"

    id = models.UUIDField(primary_key=True, default=new_id, editable=False)
    channel = models.ForeignKey(AdChannel, on_delete=models.CASCADE, related_name="known_dates")
    day = models.DateField()
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.MANUAL)
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "adsearch_known_date"
        ordering = ["day"]
        constraints = [
            models.UniqueConstraint(fields=["channel", "day"], name="adsearch_known_date_unique"),
        ]

    def __str__(self) -> str:
        return f"ad-date:{self.channel_id}:{self.day}"
