from typing import Any

from rest_framework import serializers

from crm.bonuses.models import Currency


class BonusPersonSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()


class BonusSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    employee = BonusPersonSerializer()
    awarded_on = serializers.DateField()
    reason = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    currency = serializers.ChoiceField(choices=Currency.choices)
    # Whether the viewer may delete this record.
    can_remove = serializers.BooleanField()
    awarded_by = BonusPersonSerializer()
    created_at = serializers.DateTimeField()


class BonusListSerializer(serializers.Serializer[Any]):
    results = BonusSerializer(many=True)
    can_award = serializers.BooleanField()
    # Whom the viewer may give a bonus to; empty for somebody who may not.
    candidates = BonusPersonSerializer(many=True)
    # Whether the viewer decides which managers read every department.
    can_configure = serializers.BooleanField()


class BonusCreateSerializer(serializers.Serializer[Any]):
    employee_id = serializers.UUIDField()
    awarded_on = serializers.DateField()
    reason = serializers.CharField(max_length=500, trim_whitespace=True)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    currency = serializers.ChoiceField(choices=Currency.choices)


class BonusViewerSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    sees_all = serializers.BooleanField()


class BonusViewerListSerializer(serializers.Serializer[Any]):
    results = BonusViewerSerializer(many=True)


class BonusViewerUpdateSerializer(serializers.Serializer[Any]):
    sees_all = serializers.BooleanField()
