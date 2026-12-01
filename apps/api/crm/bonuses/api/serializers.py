from typing import Any

from rest_framework import serializers


class BonusPersonSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()


class BonusSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    employee = BonusPersonSerializer()
    awarded_on = serializers.DateField()
    reason = serializers.CharField()
    awarded_by = BonusPersonSerializer()
    created_at = serializers.DateTimeField()


class BonusListSerializer(serializers.Serializer[Any]):
    results = BonusSerializer(many=True)
    can_award = serializers.BooleanField()
    # Whom the viewer may give a bonus to; empty for somebody who may not.
    candidates = BonusPersonSerializer(many=True)


class BonusCreateSerializer(serializers.Serializer[Any]):
    employee_id = serializers.UUIDField()
    awarded_on = serializers.DateField()
    reason = serializers.CharField(max_length=500, trim_whitespace=True)
