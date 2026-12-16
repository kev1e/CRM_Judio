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
