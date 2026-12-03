from typing import cast

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from crm.common.actors import Actor
from crm.daysoff import services
from crm.daysoff.api.serializers import (
    DayOffMarkSerializer,
    DayOffSubstituteResultSerializer,
    DayOffSubstituteSetSerializer,
    DayOffTableSerializer,
)
from crm.identity.api.serializers import ErrorSerializer
from crm.identity.models import User

# Every view needs a session (the API default). Whose days the viewer reads is
# decided by the domain service; everybody changes only their own.


def _actor(request: Request) -> Actor:
    return Actor.for_user(cast(User, request.user))


def _no_store(response: Response) -> Response:
    response["Cache-Control"] = "no-store"
    return response


class DaysOffView(APIView):
    @extend_schema(
        operation_id="days_off_table",
        parameters=[OpenApiParameter("month", str, description="`YYYY-MM`; the current month.")],
        responses={200: DayOffTableSerializer, 400: ErrorSerializer, 403: ErrorSerializer},
        tags=["days-off"],
    )
    def get(self, request: Request) -> Response:
        actor = _actor(request)
        first = services.parse_month(request.query_params.get("month"))
        found = services.table(actor=actor, first=first)
        return _no_store(
            Response(
                {
                    "month": f"{first.year:04d}-{first.month:02d}",
                    "first": found.first,
                    "last": found.last,
                    "today": found.today,
                    "me": cast(User, request.user).pk,
                    "groups": [
                        {
                            "kind": group.kind,
                            "id": group.id,
                            "name": group.name,
                            "people": [
                                {
                                    "id": one.pk,
                                    "name": one.display_name,
                                    "days": sorted(found.days.get(one.pk, [])),
                                    "substitutes": [
                                        {"day": day, "id": who.pk, "name": who.display_name}
                                        for day, who in sorted(
                                            found.substitutes.get(one.pk, {}).items()
                                        )
                                    ],
                                    "can_edit": one.pk in found.editable,
                                }
                                for one in group.people
                            ],
                        }
                        for group in found.groups
                    ],
                }
            )
        )

    @extend_schema(
        operation_id="days_off_mark",
        request=DayOffMarkSerializer,
        responses={
            200: DayOffMarkSerializer,
            400: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
        },
        tags=["days-off"],
    )
    def post(self, request: Request) -> Response:
        serializer = DayOffMarkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        services.mark(
            actor=_actor(request),
            day=data["day"],
            off=data["off"],
            employee_id=data.get("employee_id"),
        )
        return _no_store(Response({"day": data["day"], "off": data["off"]}))


class SubstituteView(APIView):
    """Who covers for an employee on their day off (D053)."""

    @extend_schema(
        operation_id="days_off_substitute",
        request=DayOffSubstituteSetSerializer,
        responses={
            200: DayOffSubstituteResultSerializer,
            400: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
        },
        tags=["days-off"],
    )
    def post(self, request: Request) -> Response:
        serializer = DayOffSubstituteSetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        who = services.set_substitute(
            actor=_actor(request),
            day=data["day"],
            substitute_id=data["substitute_id"],
            employee_id=data.get("employee_id"),
        )
        return _no_store(
            Response(
                {
                    "day": data["day"],
                    "substitute": None if who is None else {"id": who.pk, "name": who.display_name},
                }
            )
        )
