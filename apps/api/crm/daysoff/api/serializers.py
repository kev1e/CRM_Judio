from typing import Any

from rest_framework import serializers


class DayOffNamedSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()


class DayOffSubstituteSerializer(serializers.Serializer[Any]):
    day = serializers.DateField()
    id = serializers.UUIDField()
    name = serializers.CharField()


class DayOffPersonSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    # The person's days off inside the requested month.
    days = serializers.ListField(child=serializers.DateField())
    # Who covers for the person, for the days somebody was named.
    substitutes = DayOffSubstituteSerializer(many=True)
    # Whether the viewer may change this person's days.
    can_edit = serializers.BooleanField()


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
    # The viewer.
    me = serializers.UUIDField()
    groups = DayOffGroupSerializer(many=True)


class DayOffMarkSerializer(serializers.Serializer[Any]):
    # Whose day; the viewer's own when left out.
    employee_id = serializers.UUIDField(required=False, allow_null=True)
    day = serializers.DateField()
    off = serializers.BooleanField()


class DayOffSubstituteSetSerializer(serializers.Serializer[Any]):
    employee_id = serializers.UUIDField(required=False, allow_null=True)
    day = serializers.DateField()
    # Nobody when null.
    substitute_id = serializers.UUIDField(allow_null=True)


class DayOffSubstituteResultSerializer(serializers.Serializer[Any]):
    day = serializers.DateField()
    substitute = DayOffNamedSerializer(allow_null=True)
