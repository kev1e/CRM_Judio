from dataclasses import fields
from typing import Any, cast

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from crm.common.actors import Actor
from crm.identity.api.serializers import ErrorSerializer
from crm.identity.models import User
from crm.sales import gateway, services
from crm.sales.api.serializers import SalesDashboardSerializer, SalesSyncSerializer
from crm.sales.models import SalesSync

# Every view needs a session (the API default). Who reads the figures is decided
# by the domain service.


def _actor(request: Request) -> Actor:
    return Actor.for_user(cast(User, request.user))


def _sync_body(sync: SalesSync) -> dict[str, Any]:
    return {
        "configured": gateway.is_configured(),
        "synced_at": sync.synced_at,
        "error": sync.error,
        "rows": sync.rows,
        "skipped": sync.skipped,
    }


def _no_store(response: Response) -> Response:
    response["Cache-Control"] = "no-store"
    return response


class SalesDashboardView(APIView):
    @extend_schema(
        operation_id="sales_dashboard",
        parameters=[
            OpenApiParameter("channel", str, description="Only this channel."),
            OpenApiParameter("buyer", str, description="Only this buyer."),
        ],
        responses={200: SalesDashboardSerializer, 403: ErrorSerializer},
        tags=["sales"],
    )
    def get(self, request: Request) -> Response:
        board = services.dashboard(
            actor=_actor(request),
            channel=request.query_params.get("channel", "")[:200],
            buyer=request.query_params.get("buyer", "")[:200],
        )
        body: dict[str, Any] = {one.name: getattr(board, one.name) for one in fields(board)}
        body["sync"] = _sync_body(board.sync)
        return _no_store(Response(SalesDashboardSerializer(body).data))


class SalesRefreshView(APIView):
    @extend_schema(
        operation_id="sales_refresh",
        request=None,
        responses={200: SalesSyncSerializer, 403: ErrorSerializer},
        tags=["sales"],
    )
    def post(self, request: Request) -> Response:
        sync = services.refresh(actor=_actor(request))
        return _no_store(Response(SalesSyncSerializer(_sync_body(sync)).data))
