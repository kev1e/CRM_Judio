from typing import Any

from rest_framework import serializers


class DayOffPersonSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    # The person's days off inside the requested month.
    days = serializers.ListField(child=serializers.DateField())


class DayOffGroupSerializer(serializers.Serializer[Any]):
    # A department, a project, or `other`: people who are in neither.
    kind = serializers.ChoiceField(choices=["department", "project", "other"])
    id = serializers.UUIDField(allow_null=True)
    name = serializers.CharField(allow_blank=True)
    people = DayOffPersonSerializer(many=True)


class DayOffTableSerializer(serializers.Serializer[Any]):
    # `YYYY-MM`.
    month = serializers.CharField()
    first = serializers.DateField()
    last = serializers.DateField()
    # Days before it can no longer be changed.
    today = serializers.DateField()
    # The viewer: only this person's row can be changed.
    me = serializers.UUIDField()
    groups = DayOffGroupSerializer(many=True)


class DayOffMarkSerializer(serializers.Serializer[Any]):
    day = serializers.DateField()
    off = serializers.BooleanField()
