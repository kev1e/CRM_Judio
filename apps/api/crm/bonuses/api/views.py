from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from crm.bonuses import services
from crm.bonuses.api.serializers import (
    BonusCreateSerializer,
    BonusListSerializer,
    BonusSerializer,
)
from crm.bonuses.models import Bonus
from crm.common.actors import Actor
from crm.identity.api.serializers import ErrorSerializer
from crm.identity.models import User

# Every view needs a session (the API default). Who reads what and who may give
# a bonus is decided by the domain service.

_ERRORS = {400: ErrorSerializer, 403: ErrorSerializer, 404: ErrorSerializer}


def _actor(request: Request) -> Actor:
    return Actor.for_user(cast(User, request.user))


def _person(user: User) -> dict[str, Any]:
    return {"id": user.pk, "name": user.display_name}


def _body(bonus: Bonus) -> dict[str, Any]:
    return {
        "id": bonus.pk,
        "employee": _person(bonus.employee),
        "awarded_on": bonus.awarded_on,
        "reason": bonus.reason,
        "awarded_by": _person(bonus.awarded_by),
        "created_at": bonus.created_at,
    }


def _no_store(response: Response) -> Response:
    response["Cache-Control"] = "no-store"
    return response


class BonusCollectionView(APIView):
    @extend_schema(
        operation_id="bonuses_list",
        responses={200: BonusListSerializer, 403: ErrorSerializer},
        tags=["bonuses"],
    )
    def get(self, request: Request) -> Response:
        actor = _actor(request)
        return _no_store(
            Response(
                {
                    "results": [_body(bonus) for bonus in services.visible(actor)],
                    "can_award": services.can_award(actor),
                    "candidates": [_person(user) for user in services.candidates(actor)],
                }
            )
        )

    @extend_schema(
        operation_id="bonuses_award",
        request=BonusCreateSerializer,
        responses={201: BonusSerializer, **_ERRORS},
        tags=["bonuses"],
    )
    def post(self, request: Request) -> Response:
        serializer = BonusCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        bonus = services.award(
            actor=_actor(request),
            employee_id=data["employee_id"],
            awarded_on=data["awarded_on"],
            reason=data["reason"],
        )
        return _no_store(Response(_body(bonus), status=status.HTTP_201_CREATED))
