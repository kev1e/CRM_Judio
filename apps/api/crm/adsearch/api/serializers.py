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
