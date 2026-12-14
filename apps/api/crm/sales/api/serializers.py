from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from rest_framework import serializers


class _Money(serializers.IntegerField):
    """Whole roubles: the screen shows sums, not kopecks."""

    def to_representation(self, value: Any) -> int:
        return int(Decimal(value).to_integral_value(ROUND_HALF_UP))


class SalesSyncSerializer(serializers.Serializer[Any]):
    # Whether the spreadsheet and the Google key are set on the server.
    configured = serializers.BooleanField()
    synced_at = serializers.DateTimeField(allow_null=True)
    # "" after a success; not_configured, refused, unavailable or format otherwise.
    error = serializers.CharField(allow_blank=True)
    rows = serializers.IntegerField()
    skipped = serializers.IntegerField()


class DebtorSerializer(serializers.Serializer[Any]):
    name = serializers.CharField()
    amount = _Money()
    count = serializers.IntegerField()
    oldest = serializers.DateField(allow_null=True)


class SalesMonthSerializer(serializers.Serializer[Any]):
    month = serializers.DateField()
    total = _Money()
    # The same month a year earlier.
    last_year = _Money()
    # Of `total`: paid, still owed, and the number of sales.
    paid = _Money()
    debt = _Money()
    count = serializers.IntegerField()


class BuyerLineSerializer(serializers.Serializer[Any]):
    name = serializers.CharField()
    amount = _Money()
    count = serializers.IntegerField()
    debt = _Money()


class SalesDashboardSerializer(serializers.Serializer[Any]):
    sync = SalesSyncSerializer()
    channels = serializers.ListField(child=serializers.CharField())
    buyers = serializers.ListField(child=serializers.CharField())
    channel = serializers.CharField(allow_blank=True)
    buyer = serializers.CharField(allow_blank=True)
    debt_total = _Money()
    debt_count = serializers.IntegerField()
    # The largest debtors; the rest is `debt_other`.
    debtors = DebtorSerializer(many=True)
    debt_other = _Money()
    month = serializers.DateField()
    month_total = _Money()
    month_paid = _Money()
    month_debt = _Money()
    month_count = serializers.IntegerField()
    month_last_year = _Money()
    months = SalesMonthSerializer(many=True)
    top_buyers = BuyerLineSerializer(many=True)
