from typing import Any, cast
from uuid import UUID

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
    BonusViewerListSerializer,
    BonusViewerSerializer,
    BonusViewerUpdateSerializer,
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


def _body(bonus: Bonus, *, can_remove: bool) -> dict[str, Any]:
    return {
        "amount": None if bonus.amount is None else f"{bonus.amount:.2f}",
        "currency": bonus.currency,
        "can_remove": can_remove,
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
        removable = set(services.removable(actor).values_list("pk", flat=True))
        return _no_store(
            Response(
                {
                    "can_configure": services.can_configure(actor),
                    "results": [
                        _body(bonus, can_remove=bonus.pk in removable)
                        for bonus in services.visible(actor)
                    ],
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
            amount=data["amount"],
            currency=data["currency"],
        )
        return _no_store(Response(_body(bonus, can_remove=True), status=status.HTTP_201_CREATED))


class BonusView(APIView):
    @extend_schema(
        operation_id="bonuses_remove", responses={204: None, **_ERRORS}, tags=["bonuses"]
    )
    def delete(self, request: Request, bonus_id: UUID) -> Response:
        services.remove(actor=_actor(request), bonus_id=bonus_id)
        return _no_store(Response(status=status.HTTP_204_NO_CONTENT))


def _viewer(viewer: services.Viewer) -> dict[str, Any]:
    return {"id": viewer.user.pk, "name": viewer.user.display_name, "sees_all": viewer.sees_all}


class BonusViewersView(APIView):
    """Which managers read the bonuses of every department (D046)."""

    @extend_schema(
        operation_id="bonuses_viewers",
        responses={200: BonusViewerListSerializer, 403: ErrorSerializer},
        tags=["bonuses"],
    )
    def get(self, request: Request) -> Response:
        found = services.viewers(actor=_actor(request))
        return _no_store(Response({"results": [_viewer(one) for one in found]}))


class BonusViewerView(APIView):
    @extend_schema(
        operation_id="bonuses_viewer_update",
        request=BonusViewerUpdateSerializer,
        responses={200: BonusViewerSerializer, **_ERRORS},
        tags=["bonuses"],
    )
    def patch(self, request: Request, user_id: UUID) -> Response:
        serializer = BonusViewerUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        viewer = services.set_sees_all(
            actor=_actor(request),
            user_id=user_id,
            sees_all=serializer.validated_data["sees_all"],
        )
        return _no_store(Response(_viewer(viewer)))
