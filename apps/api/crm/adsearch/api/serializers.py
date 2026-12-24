from typing import Any

from rest_framework import serializers


class AdChannelSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    # How to show it: "@username", or "ID 123" for a channel given by its number.
    name = serializers.CharField()
    title = serializers.CharField(allow_blank=True)
    # pending, ok, not_found, unavailable, forbidden or temp_error.
    access_status = serializers.CharField()
    is_selected = serializers.BooleanField()
    known_dates = serializers.ListField(child=serializers.DateField())


class AdChannelListSerializer(serializers.Serializer[Any]):
    results = AdChannelSerializer(many=True)


class AdChannelsAddSerializer(serializers.Serializer[Any]):
    # A pasted list: one channel per line, or separated by commas or spaces.
    text = serializers.CharField(max_length=200_000, trim_whitespace=False)


class AdChannelInvalidSerializer(serializers.Serializer[Any]):
    input = serializers.CharField()
    # empty, invalid_format or invite_link.
    code = serializers.CharField()


class AdChannelsAddedSerializer(serializers.Serializer[Any]):
    added = AdChannelSerializer(many=True)
    duplicates = serializers.IntegerField()
    invalid = AdChannelInvalidSerializer(many=True)


class AdChannelUpdateSerializer(serializers.Serializer[Any]):
    is_selected = serializers.BooleanField()


class AdDatesAddSerializer(serializers.Serializer[Any]):
    days = serializers.ListField(child=serializers.DateField(), min_length=1, max_length=366)


class AdAccountSerializer(serializers.Serializer[Any]):
    # Whether the working Telegram account is set up on the server.
    configured = serializers.BooleanField()
    # "" or why the last use of the account failed: session_invalid, not_configured.
    error = serializers.CharField(allow_blank=True)
    # Telegram asked to wait until this moment; null when it did not.
    flood_until = serializers.DateTimeField(allow_null=True)
    # Whether a language model judges the posts (D072).
    ai = serializers.BooleanField()


class AdJobChannelErrorSerializer(serializers.Serializer[Any]):
    channel = serializers.CharField()
    # not_found, access_error, forbidden, check_error, no_known_dates or duplicate.
    code = serializers.CharField()


class AdJobSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    mode = serializers.CharField()
    # queued, running, pause_requested, paused, waiting_rate_limit, cancel_requested,
    # completed, completed_with_errors, failed or cancelled.
    status = serializers.CharField()
    started_by = serializers.CharField()
    created_at = serializers.DateTimeField()
    finished_at = serializers.DateTimeField(allow_null=True)
    channels_total = serializers.IntegerField()
    channels_processed = serializers.IntegerField()
    dates_total = serializers.IntegerField()
    dates_processed = serializers.IntegerField()
    messages_processed = serializers.IntegerField()
    ads_found = serializers.IntegerField()
    possible_ads_found = serializers.IntegerField()
    ai_checked = serializers.IntegerField()
    ai_failed = serializers.IntegerField()
    errors_count = serializers.IntegerField()
    current_channel = serializers.CharField(allow_blank=True)
    rate_limit_until = serializers.DateTimeField(allow_null=True)
    active_seconds = serializers.IntegerField()
    # Why a failed search failed: session_invalid, not_configured or internal_error.
    error_code = serializers.CharField(allow_blank=True)
    # Channels the search could not read or left out.
    channel_errors = AdJobChannelErrorSerializer(many=True)


class AdSearchSerializer(serializers.Serializer[Any]):
    account = AdAccountSerializer()
    # The search in progress, or the last one; null before the first.
    job = AdJobSerializer(allow_null=True)


class AdJobCreateSerializer(serializers.Serializer[Any]):
    mode = serializers.CharField(max_length=20)
    days_before = serializers.IntegerField(min_value=0, max_value=30, required=False, default=0)
    days_after = serializers.IntegerField(min_value=0, max_value=30, required=False, default=0)
    date_from = serializers.DateField(required=False, allow_null=True, default=None)
    date_to = serializers.DateField(required=False, allow_null=True, default=None)
    extra_period = serializers.CharField(
        max_length=20, required=False, allow_null=True, default=None
    )
    native_ads = serializers.BooleanField(required=False, default=True)
    max_posts_per_channel = serializers.IntegerField(
        min_value=1, max_value=1_000_000, required=False, allow_null=True, default=None
    )
    confirm_unlimited = serializers.BooleanField(required=False, default=False)


class AdKnownMatchSerializer(serializers.Serializer[Any]):
    day = serializers.DateField()
    # Days between the known day and the publication: 0 is the same day.
    diff = serializers.IntegerField()


class AdSignalSerializer(serializers.Serializer[Any]):
    code = serializers.CharField()
    title = serializers.CharField()
    weight = serializers.IntegerField()
    evidence = serializers.CharField()


class AdResultSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    channel_id = serializers.UUIDField()
    channel = serializers.CharField()
    published_at = serializers.DateTimeField()
    short_description = serializers.CharField(allow_blank=True)
    media_type = serializers.CharField(allow_blank=True)
    has_image = serializers.BooleanField()
    has_video = serializers.BooleanField()
    views = serializers.IntegerField(allow_null=True)
    # Built by the CRM: https://t.me/<channel>/<message>.
    post_url = serializers.CharField()
    ad_score = serializers.IntegerField()
    # ad, possible_ad or not_ad.
    automatic_classification = serializers.CharField()
    # manual_ad, manual_rejected or "".
    manual_classification = serializers.CharField(allow_blank=True)
    manual_by = serializers.CharField(allow_blank=True)
    checked_at = serializers.DateTimeField(allow_null=True)
    known_dates = AdKnownMatchSerializer(many=True)
    # What the language model said: "ad", "native" or "" (not asked, or nothing).
    ai_verdict = serializers.CharField(allow_blank=True)
    ai_confidence = serializers.IntegerField(allow_null=True)
    ai_advertiser = serializers.CharField(allow_blank=True)
    ai_reason = serializers.CharField(allow_blank=True)


class AdResultDetailSerializer(AdResultSerializer):
    text = serializers.CharField(allow_blank=True)
    signals = AdSignalSerializer(many=True)


class AdResultListSerializer(serializers.Serializer[Any]):
    results = AdResultSerializer(many=True)
    total = serializers.IntegerField()
    # Counts of the whole search, whatever the filters.
    ads = serializers.IntegerField()
    possible = serializers.IntegerField()
    native = serializers.IntegerField()
    rejected = serializers.IntegerField()


class AdResultQuerySerializer(serializers.Serializer[Any]):
    tab = serializers.ChoiceField(
        choices=["ads", "possible", "native", "all"], required=False, default="ads"
    )
    q = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    channel_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    published_from = serializers.DateField(required=False, allow_null=True, default=None)
    published_to = serializers.DateField(required=False, allow_null=True, default=None)
    known_day = serializers.DateField(required=False, allow_null=True, default=None)
    min_score = serializers.IntegerField(
        min_value=0, max_value=100, required=False, allow_null=True, default=None
    )
    has_image = serializers.BooleanField(required=False, allow_null=True, default=None)
    has_video = serializers.BooleanField(required=False, allow_null=True, default=None)
    include_rejected = serializers.BooleanField(required=False, default=False)
    sort = serializers.ChoiceField(
        choices=["published_at", "ad_score", "views", "channel"],
        required=False,
        default="published_at",
    )
    order = serializers.ChoiceField(choices=["asc", "desc"], required=False, default="desc")
    offset = serializers.IntegerField(min_value=0, required=False, default=0)
    limit = serializers.IntegerField(min_value=1, max_value=100, required=False, default=30)


class AdVerdictSerializer(serializers.Serializer[Any]):
    # manual_ad, manual_rejected, or null to take the verdict back.
    manual_classification = serializers.ChoiceField(
        choices=["manual_ad", "manual_rejected"], allow_null=True
    )


class AdDateOutcomeSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    channel = serializers.CharField()
    day = serializers.DateField()
    # found, possible_match, not_found, access_error, check_error or not_checked.
    status = serializers.CharField()
    messages_checked = serializers.IntegerField()
    ads_found = serializers.IntegerField()
    possible_ads_found = serializers.IntegerField()


class AdDateOutcomeListSerializer(serializers.Serializer[Any]):
    results = AdDateOutcomeSerializer(many=True)


class AdImportRequestSerializer(serializers.Serializer[Any]):
    # An .xlsx or .csv file, or `text`: a table pasted from a spreadsheet.
    file = serializers.FileField(required=False)
    text = serializers.CharField(required=False, allow_blank=True, max_length=2_000_000)
    sheet = serializers.CharField(required=False, allow_blank=True, max_length=255)
    # Left out: decided by the content.
    has_header = serializers.BooleanField(required=False, allow_null=True, default=None)
    channel_col = serializers.IntegerField(required=False, min_value=0, max_value=49)
    # -1: the file has no column of days.
    date_col = serializers.IntegerField(required=False, min_value=-1, max_value=49)
    date_order = serializers.ChoiceField(choices=["dmy", "mdy"], required=False)
    # False: only show what would be imported.
    confirm = serializers.BooleanField(required=False, default=False)


class AdImportMappingSerializer(serializers.Serializer[Any]):
    sheet = serializers.CharField(allow_null=True)
    has_header = serializers.BooleanField()
    channel_col = serializers.IntegerField(allow_null=True)
    date_col = serializers.IntegerField(allow_null=True)
    date_order = serializers.CharField(allow_null=True)


class AdImportRowSerializer(serializers.Serializer[Any]):
    row = serializers.IntegerField()
    channel = serializers.CharField(allow_blank=True)
    date = serializers.CharField(allow_blank=True)
    parsed_date = serializers.DateField(allow_null=True)
    # ok, duplicate or error.
    status = serializers.CharField()
    error = serializers.CharField(allow_null=True)


class AdImportErrorSerializer(serializers.Serializer[Any]):
    row = serializers.IntegerField()
    channel = serializers.CharField(allow_blank=True)
    date = serializers.CharField(allow_blank=True)
    # formula, channel_missing, invalid_format, invite_link or invalid_date.
    error = serializers.CharField()


class AdImportedSerializer(serializers.Serializer[Any]):
    channels_added = serializers.IntegerField()
    channels_existing = serializers.IntegerField()
    dates_added = serializers.IntegerField()
    dates_duplicates = serializers.IntegerField()
    invalid_rows = serializers.IntegerField()


class AdImportSerializer(serializers.Serializer[Any]):
    kind = serializers.CharField()
    sheets = serializers.ListField(child=serializers.CharField())
    mapping = AdImportMappingSerializer()
    headers = serializers.ListField(child=serializers.CharField(allow_blank=True))
    total_rows = serializers.IntegerField()
    valid_rows = serializers.IntegerField()
    duplicate_rows = serializers.IntegerField()
    invalid_rows = serializers.IntegerField()
    unique_channels = serializers.IntegerField()
    unique_dates = serializers.IntegerField()
    needs_date_order = serializers.BooleanField()
    preview = AdImportRowSerializer(many=True)
    row_errors = AdImportErrorSerializer(many=True)
    # Null while the file is only being looked at.
    imported = AdImportedSerializer(allow_null=True)
