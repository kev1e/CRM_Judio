from typing import Any

from rest_framework import serializers


class SheetSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    url = serializers.URLField()
    added_by = serializers.CharField()
    # Whether the viewer may take this table out of the section.
    can_remove = serializers.BooleanField()


class SheetListSerializer(serializers.Serializer[Any]):
    results = SheetSerializer(many=True)
    # Whether the viewer adds tables.
    can_manage = serializers.BooleanField()


class SheetCreateSerializer(serializers.Serializer[Any]):
    name = serializers.CharField(max_length=150, trim_whitespace=True)
    url = serializers.CharField(max_length=500, trim_whitespace=True)
