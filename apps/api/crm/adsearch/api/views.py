from datetime import date
from typing import Any, cast
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from crm.adsearch import jobs, services
from crm.adsearch.api.serializers import (
    AdChannelListSerializer,
    AdChannelsAddedSerializer,
    AdChannelsAddSerializer,
    AdChannelSerializer,
    AdChannelUpdateSerializer,
    AdDatesAddSerializer,
    AdJobCreateSerializer,
    AdJobSerializer,
    AdSearchSerializer,
)
from crm.adsearch.jobs import JobRequest
from crm.adsearch.models import AdChannel, AdScanJob, AdScanJobChannel, JobChannelStatus
from crm.common.actors import Actor
from crm.identity.api.serializers import ErrorSerializer
from crm.identity.models import User

# Every view needs a session (the API default). Who uses the section is decided
# by the domain service.

_ERRORS = {400: ErrorSerializer, 403: ErrorSerializer, 404: ErrorSerializer}


def _actor(request: Request) -> Actor:
    return Actor.for_user(cast(User, request.user))


def _body(channel: AdChannel) -> dict[str, Any]:
    return {
        "id": channel.pk,
        "name": (
            f"@{channel.username}"
            if channel.username
            else f"ID {channel.telegram_channel_id}"
            if channel.telegram_channel_id
            else channel.input_identifier
        ),
        "title": channel.title,
        "access_status": channel.access_status,
        "is_selected": channel.is_selected,
        "known_dates": [known.day for known in channel.known_dates.all()],
    }


def _no_store(response: Response) -> Response:
    response["Cache-Control"] = "no-store"
    return response


def _one(channel: AdChannel) -> Response:
    fresh = AdChannel.objects.prefetch_related("known_dates").get(pk=channel.pk)
    return _no_store(Response(_body(fresh)))


class AdChannelCollectionView(APIView):
    @extend_schema(
        operation_id="ad_search_channels",
        responses={200: AdChannelListSerializer, 403: ErrorSerializer},
        tags=["ad-search"],
    )
    def get(self, request: Request) -> Response:
        found = services.channels(_actor(request))
        return _no_store(Response({"results": [_body(channel) for channel in found]}))

    @extend_schema(
        operation_id="ad_search_channels_add",
        request=AdChannelsAddSerializer,
        responses={200: AdChannelsAddedSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def post(self, request: Request) -> Response:
        serializer = AdChannelsAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = services.add_channels(
            actor=_actor(request), text=serializer.validated_data["text"]
        )
        added = AdChannel.objects.prefetch_related("known_dates").filter(
            pk__in=[channel.pk for channel in result.added]
        )
        return _no_store(
            Response(
                {
                    "added": [_body(channel) for channel in added],
                    "duplicates": result.duplicates,
                    "invalid": [{"input": text, "code": code} for text, code in result.invalid],
                }
            )
        )


class AdChannelView(APIView):
    @extend_schema(
        operation_id="ad_search_channel_update",
        request=AdChannelUpdateSerializer,
        responses={200: AdChannelSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def patch(self, request: Request, channel_id: UUID) -> Response:
        serializer = AdChannelUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        channel = services.select_channel(
            actor=_actor(request),
            channel_id=channel_id,
            selected=serializer.validated_data["is_selected"],
        )
        return _one(channel)

    @extend_schema(
        operation_id="ad_search_channel_remove",
        responses={204: None, **_ERRORS},
        tags=["ad-search"],
    )
    def delete(self, request: Request, channel_id: UUID) -> Response:
        services.remove_channel(actor=_actor(request), channel_id=channel_id)
        return _no_store(Response(status=status.HTTP_204_NO_CONTENT))


class AdChannelDatesView(APIView):
    @extend_schema(
        operation_id="ad_search_dates_add",
        request=AdDatesAddSerializer,
        responses={200: AdChannelSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def post(self, request: Request, channel_id: UUID) -> Response:
        serializer = AdDatesAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        channel = services.add_dates(
            actor=_actor(request), channel_id=channel_id, days=serializer.validated_data["days"]
        )
        return _one(channel)


class AdChannelDateView(APIView):
    @extend_schema(
        operation_id="ad_search_date_remove",
        responses={200: AdChannelSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def delete(self, request: Request, channel_id: UUID, day: str) -> Response:
        try:
            parsed = date.fromisoformat(day)
        except ValueError:
            return _no_store(
                Response(
                    {
                        "error": {
                            "code": "ad_date_not_found",
                            "message": "No such day.",
                            "details": None,
                        }
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )
            )
        channel = services.remove_date(actor=_actor(request), channel_id=channel_id, day=parsed)
        return _one(channel)


def _channel_name(snapshot: dict[str, Any]) -> str:
    if snapshot.get("username"):
        return f"@{snapshot['username']}"
    return str(snapshot.get("title") or snapshot.get("input_identifier") or "")


def _job_body(job: AdScanJob) -> dict[str, Any]:
    failed = AdScanJobChannel.objects.filter(
        job=job, status__in=[JobChannelStatus.ERROR, JobChannelStatus.SKIPPED]
    )
    return {
        "id": job.pk,
        "mode": job.mode,
        "status": job.status,
        "started_by": job.created_by.display_name,
        "created_at": job.created_at,
        "finished_at": job.finished_at,
        "channels_total": job.channels_total,
        "channels_processed": job.channels_processed,
        "dates_total": job.dates_total,
        "dates_processed": job.dates_processed,
        "messages_processed": job.messages_processed,
        "ads_found": job.ads_found,
        "possible_ads_found": job.possible_ads_found,
        "errors_count": job.errors_count,
        "current_channel": job.current_channel,
        "rate_limit_until": job.rate_limit_until,
        "active_seconds": job.active_seconds,
        "error_code": job.error_code,
        "channel_errors": [
            {"channel": _channel_name(link.snapshot), "code": link.error_code} for link in failed
        ],
    }


class AdSearchView(APIView):
    """The search: the state of the Telegram account and the job in progress or
    the last one; starting a new search."""

    @extend_schema(
        operation_id="ad_search_state",
        responses={200: AdSearchSerializer, 403: ErrorSerializer},
        tags=["ad-search"],
    )
    def get(self, request: Request) -> Response:
        actor = _actor(request)
        account = jobs.account(actor)
        job = jobs.latest_job(actor)
        return _no_store(
            Response(
                {
                    "account": {
                        "configured": account.configured,
                        "error": account.error,
                        "flood_until": account.flood_until,
                    },
                    "job": _job_body(job) if job is not None else None,
                }
            )
        )

    @extend_schema(
        operation_id="ad_search_start",
        request=AdJobCreateSerializer,
        responses={201: AdJobSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def post(self, request: Request) -> Response:
        serializer = AdJobCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = jobs.create_job(
            actor=_actor(request), request=JobRequest(**serializer.validated_data)
        )
        return _no_store(Response(_job_body(job), status=status.HTTP_201_CREATED))


class AdSearchActionView(APIView):
    @extend_schema(
        operation_id="ad_search_steer",
        request=None,
        responses={200: AdJobSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def post(self, request: Request, job_id: UUID, action: str) -> Response:
        job = jobs.transition(actor=_actor(request), job_id=job_id, action=action)
        job = AdScanJob.objects.select_related("created_by").get(pk=job.pk)
        return _no_store(Response(_job_body(job)))
