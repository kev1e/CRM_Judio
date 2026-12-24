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


class ScanMode(models.TextChoices):
    EXACT_DATE = "exact_date"
    DATE_RANGE = "date_range"
    FULL_HISTORY = "full_history"
    LAST_YEAR = "last_year"
    LAST_90_DAYS = "last_90_days"
    LAST_30_DAYS = "last_30_days"
    CUSTOM_PERIOD = "custom_period"
    COMBINED = "combined"


# The modes that read around the known days.
DATE_MODES = frozenset({ScanMode.EXACT_DATE, ScanMode.DATE_RANGE, ScanMode.COMBINED})
EXTRA_PERIODS = frozenset(
    {
        ScanMode.LAST_30_DAYS,
        ScanMode.LAST_90_DAYS,
        ScanMode.LAST_YEAR,
        ScanMode.CUSTOM_PERIOD,
        ScanMode.FULL_HISTORY,
    }
)


class JobStatus(models.TextChoices):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSE_REQUESTED = "pause_requested"
    PAUSED = "paused"
    WAITING_RATE_LIMIT = "waiting_rate_limit"
    CANCEL_REQUESTED = "cancel_requested"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"
    CANCELLED = "cancelled"


ACTIVE_JOB_STATUSES = frozenset(
    {
        JobStatus.QUEUED,
        JobStatus.RUNNING,
        JobStatus.PAUSE_REQUESTED,
        JobStatus.PAUSED,
        JobStatus.WAITING_RATE_LIMIT,
        JobStatus.CANCEL_REQUESTED,
    }
)


class Availability(models.TextChoices):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    ACCESS_ERROR = "access_error"
    CHECK_ERROR = "check_error"


class Classification(models.TextChoices):
    AD = "ad"
    POSSIBLE_AD = "possible_ad"
    NOT_AD = "not_ad"
    MANUAL_AD = "manual_ad"
    MANUAL_REJECTED = "manual_rejected"


class DateOutcomeStatus(models.TextChoices):
    FOUND = "found"
    POSSIBLE_MATCH = "possible_match"
    NOT_FOUND = "not_found"
    ACCESS_ERROR = "access_error"
    CHECK_ERROR = "check_error"
    NOT_CHECKED = "not_checked"


class JobChannelStatus(models.TextChoices):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"
    SKIPPED = "skipped"


class AdSearchState(models.Model):
    """What the worker knows about the Telegram account that reads the channels:
    one row. Telegram's "wait" (FloodWait) is kept here, so that a pause, a
    restart or a new search cannot get around it."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    # No request may be sent to Telegram before this moment.
    flood_until = models.DateTimeField(null=True, blank=True)
    # Empty when the last use of the account went well; otherwise a short code.
    account_error = models.CharField(max_length=40, blank=True)
    checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "adsearch_state"
        constraints = [models.CheckConstraint(condition=Q(id=1), name="adsearch_state_single_row")]

    def __str__(self) -> str:
        return "adsearch-state"


class AdScanJob(models.Model):
    """One search. It takes a snapshot of the channels, the known days and the
    settings when it is started; later changes of the list do not touch it."""

    id = models.UUIDField(primary_key=True, default=new_id, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    mode = models.CharField(max_length=20, choices=ScanMode.choices)
    status = models.CharField(max_length=24, choices=JobStatus.choices, default=JobStatus.QUEUED)
    timezone = models.CharField(max_length=64)
    days_before = models.PositiveSmallIntegerField(default=0)
    days_after = models.PositiveSmallIntegerField(default=0)
    date_from = models.DateField(null=True, blank=True)
    date_to = models.DateField(null=True, blank=True)
    # native_ads, max_posts_per_channel, extra_period.
    options = models.JSONField(default=dict)
    # The classifier's rules as they were at the start.
    classifier_rules = models.JSONField(default=dict)
    channels_total = models.PositiveIntegerField(default=0)
    channels_processed = models.PositiveIntegerField(default=0)
    dates_total = models.PositiveIntegerField(default=0)
    dates_processed = models.PositiveIntegerField(default=0)
    messages_processed = models.PositiveIntegerField(default=0)
    ads_found = models.PositiveIntegerField(default=0)
    possible_ads_found = models.PositiveIntegerField(default=0)
    # Posts the language model judged, and posts it could not judge (D072).
    ai_checked = models.PositiveIntegerField(default=0)
    ai_failed = models.PositiveIntegerField(default=0)
    errors_count = models.PositiveIntegerField(default=0)
    current_channel = models.CharField(max_length=255, blank=True)
    rate_limit_until = models.DateTimeField(null=True, blank=True)
    active_seconds = models.PositiveIntegerField(default=0)
    # Why the search failed, as a short code; empty otherwise.
    error_code = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(db_default=Now())
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    # The worker's sign of life while it runs the search.
    heartbeat_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "adsearch_job"
        ordering = ["-created_at", "-id"]
        constraints = [
            # One search at a time: the Telegram account is one (D069).
            models.UniqueConstraint(
                models.Value(1),
                # Sorted: a set has no order, and the migration must not change by itself.
                condition=Q(status__in=sorted(status.value for status in ACTIVE_JOB_STATUSES)),
                name="adsearch_job_one_active",
            ),
        ]

    def __str__(self) -> str:
        return f"ad-job:{self.pk}"


class AdScanJobChannel(models.Model):
    """A channel inside a search: its snapshot, where the reading stands, how it ended."""

    id = models.BigAutoField(primary_key=True)
    job = models.ForeignKey(AdScanJob, on_delete=models.CASCADE, related_name="job_channels")
    channel = models.ForeignKey(AdChannel, on_delete=models.CASCADE, related_name="+")
    snapshot = models.JSONField(default=dict)
    known_dates = models.JSONField(default=list)
    intervals = models.JSONField(null=True, blank=True)
    checkpoint = models.JSONField(default=dict)
    status = models.CharField(
        max_length=16, choices=JobChannelStatus.choices, default=JobChannelStatus.PENDING
    )
    messages_processed = models.PositiveIntegerField(default=0)
    error_code = models.CharField(max_length=32, blank=True)

    class Meta:
        db_table = "adsearch_job_channel"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["job", "channel"], name="adsearch_job_channel_unique"),
        ]

    def __str__(self) -> str:
        return f"ad-job-channel:{self.pk}"


class AdScanResult(models.Model):
    """A publication the search took for an advertisement, or a possible one.
    The text of other posts is never stored."""

    id = models.BigAutoField(primary_key=True)
    job = models.ForeignKey(AdScanJob, on_delete=models.CASCADE, related_name="results")
    channel = models.ForeignKey(AdChannel, on_delete=models.CASCADE, related_name="+")
    telegram_message_id = models.BigIntegerField()
    grouped_id = models.BigIntegerField(null=True, blank=True)
    # Every message of an album; empty for a single message.
    album_message_ids = models.JSONField(default=list)
    published_at = models.DateTimeField()
    text = models.TextField(blank=True)
    short_description = models.CharField(max_length=200, blank=True)
    media_type = models.CharField(max_length=16, blank=True)
    has_image = models.BooleanField(default=False)
    has_video = models.BooleanField(default=False)
    views = models.PositiveIntegerField(null=True, blank=True)
    post_url = models.CharField(max_length=255)
    ad_score = models.PositiveSmallIntegerField(default=0)
    signals = models.JSONField(default=list)
    # Known days whose window holds the post: [{"day": "2026-12-01", "diff": 0}].
    date_matches = models.JSONField(default=list)
    automatic_classification = models.CharField(max_length=16, choices=Classification.choices)
    # A person's verdict, kept apart from the automatic one; empty when there is none.
    manual_classification = models.CharField(
        max_length=16, choices=Classification.choices, blank=True
    )
    manual_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # What the language model said (D072); empty when it was not asked or did
    # not answer. "ad" or "native".
    ai_verdict = models.CharField(max_length=8, blank=True)
    ai_confidence = models.PositiveSmallIntegerField(null=True, blank=True)
    ai_advertiser = models.CharField(max_length=200, blank=True)
    ai_reason = models.CharField(max_length=500, blank=True)
    availability = models.CharField(
        max_length=16, choices=Availability.choices, default=Availability.AVAILABLE
    )
    checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "adsearch_result"
        ordering = ["-published_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["job", "channel", "telegram_message_id"], name="adsearch_result_message"
            ),
            models.CheckConstraint(
                condition=Q(ad_score__lte=100), name="adsearch_result_score_range"
            ),
        ]
        indexes = [models.Index(fields=["job", "availability"], name="adsearch_result_listing")]

    def __str__(self) -> str:
        return f"ad-result:{self.pk}"

    @property
    def effective_classification(self) -> str:
        return self.manual_classification or self.automatic_classification


class AdDateOutcome(models.Model):
    """What a search found for one known day of one channel."""

    id = models.BigAutoField(primary_key=True)
    job = models.ForeignKey(AdScanJob, on_delete=models.CASCADE, related_name="date_outcomes")
    channel = models.ForeignKey(AdChannel, on_delete=models.CASCADE, related_name="+")
    day = models.DateField()
    status = models.CharField(
        max_length=16, choices=DateOutcomeStatus.choices, default=DateOutcomeStatus.NOT_CHECKED
    )
    messages_checked = models.PositiveIntegerField(default=0)
    ads_found = models.PositiveIntegerField(default=0)
    possible_ads_found = models.PositiveIntegerField(default=0)
    error_code = models.CharField(max_length=32, blank=True)

    class Meta:
        db_table = "adsearch_date_outcome"
        ordering = ["day", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["job", "channel", "day"], name="adsearch_date_outcome_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"ad-outcome:{self.pk}"
