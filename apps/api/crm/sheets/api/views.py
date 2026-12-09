from typing import Any, cast
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from crm.common.actors import Actor
from crm.identity.api.serializers import ErrorSerializer
from crm.identity.models import User
from crm.sheets import services
from crm.sheets.api.serializers import (
    SheetCreateSerializer,
    SheetListSerializer,
    SheetSerializer,
)
from crm.sheets.models import Sheet

# Every view needs a session (the API default). Who reads the section and who
# changes it is decided by the domain service.

_ERRORS = {400: ErrorSerializer, 403: ErrorSerializer, 404: ErrorSerializer}


def _actor(request: Request) -> Actor:
    return Actor.for_user(cast(User, request.user))


def _body(sheet: Sheet, actor: Actor) -> dict[str, Any]:
    return {
        "id": sheet.pk,
        "name": sheet.name,
        "url": sheet.url,
        "added_by": sheet.created_by.display_name,
        "can_remove": services.can_remove(actor, sheet),
    }


def _no_store(response: Response) -> Response:
    response["Cache-Control"] = "no-store"
    return response


class SheetCollectionView(APIView):
    @extend_schema(
        operation_id="sheets_list",
        responses={200: SheetListSerializer, 403: ErrorSerializer},
        tags=["sheets"],
    )
    def get(self, request: Request) -> Response:
        actor = _actor(request)
        return _no_store(
            Response(
                {
                    "results": [_body(sheet, actor) for sheet in services.visible(actor)],
                    "can_manage": services.can_manage(actor),
                }
            )
        )

    @extend_schema(
        operation_id="sheets_add",
        request=SheetCreateSerializer,
        responses={201: SheetSerializer, **_ERRORS},
        tags=["sheets"],
    )
    def post(self, request: Request) -> Response:
        serializer = SheetCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        actor = _actor(request)
        sheet = services.add(actor=actor, **serializer.validated_data)
        return _no_store(Response(_body(sheet, actor), status=status.HTTP_201_CREATED))


class SheetView(APIView):
    @extend_schema(operation_id="sheets_remove", responses={204: None, **_ERRORS}, tags=["sheets"])
    def delete(self, request: Request, sheet_id: UUID) -> Response:
        services.remove(actor=_actor(request), sheet_id=sheet_id)
        return _no_store(Response(status=status.HTTP_204_NO_CONTENT))
