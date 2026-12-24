from datetime import date
from typing import Any, cast
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from crm.adsearch import imports, jobs, results, services
from crm.adsearch.api.serializers import (
    AdChannelListSerializer,
    AdChannelsAddedSerializer,
    AdChannelsAddSerializer,
    AdChannelSerializer,
    AdChannelUpdateSerializer,
    AdDateOutcomeListSerializer,
    AdDatesAddSerializer,
    AdImportRequestSerializer,
    AdImportSerializer,
    AdJobCreateSerializer,
    AdJobSerializer,
    AdResultDetailSerializer,
    AdResultListSerializer,
    AdResultQuerySerializer,
    AdSearchSerializer,
    AdVerdictSerializer,
)
from crm.adsearch.jobs import JobRequest
from crm.adsearch.models import (
    AdChannel,
    AdScanJob,
    AdScanJobChannel,
    AdScanResult,
    JobChannelStatus,
)
from crm.common.actors import Actor
from crm.common.exceptions import DomainError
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
        "ai_checked": job.ai_checked,
        "ai_failed": job.ai_failed,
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
                        "ai": account.ai,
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


def _shown(channel: AdChannel) -> str:
    return (
        f"@{channel.username}" if channel.username else (channel.title or channel.input_identifier)
    )


def _result_body(result: AdScanResult, *, full: bool = False) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": result.pk,
        "channel_id": result.channel_id,
        "channel": _shown(result.channel),
        "published_at": result.published_at,
        "short_description": result.short_description,
        "media_type": result.media_type,
        "has_image": result.has_image,
        "has_video": result.has_video,
        "views": result.views,
        "post_url": result.post_url,
        "ad_score": result.ad_score,
        "automatic_classification": result.automatic_classification,
        "manual_classification": result.manual_classification,
        "manual_by": result.manual_by.display_name if result.manual_by else "",
        "checked_at": result.checked_at,
        "known_dates": result.date_matches,
        "ai_verdict": result.ai_verdict,
        "ai_confidence": result.ai_confidence,
        "ai_advertiser": result.ai_advertiser,
        "ai_reason": result.ai_reason,
    }
    if full:
        body["text"] = result.text
        body["signals"] = result.signals
    return body


class AdResultListView(APIView):
    @extend_schema(
        operation_id="ad_search_results",
        parameters=[AdResultQuerySerializer],
        responses={200: AdResultListSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def get(self, request: Request, job_id: UUID) -> Response:
        query = AdResultQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        page = results.listing(
            actor=_actor(request),
            job_id=job_id,
            filters=results.Filters(
                tab=data["tab"],
                query=data["q"],
                channel_id=data["channel_id"],
                published_from=data["published_from"],
                published_to=data["published_to"],
                known_day=data["known_day"],
                min_score=data["min_score"],
                has_image=data["has_image"],
                has_video=data["has_video"],
                include_rejected=data["include_rejected"],
                sort=data["sort"],
                descending=data["order"] == "desc",
                offset=data["offset"],
                limit=data["limit"],
            ),
        )
        return _no_store(
            Response(
                {
                    "results": [_result_body(one) for one in page.items],
                    "total": page.total,
                    "ads": page.ads,
                    "possible": page.possible,
                    "rejected": page.rejected,
                    "native": page.native,
                }
            )
        )


class AdResultView(APIView):
    @extend_schema(
        operation_id="ad_search_result",
        responses={200: AdResultDetailSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def get(self, request: Request, result_id: int) -> Response:
        found = results.detail(actor=_actor(request), result_id=result_id)
        return _no_store(Response(_result_body(found, full=True)))

    @extend_schema(
        operation_id="ad_search_result_classify",
        request=AdVerdictSerializer,
        responses={200: AdResultDetailSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def patch(self, request: Request, result_id: int) -> Response:
        serializer = AdVerdictSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        found = results.classify_manually(
            actor=_actor(request),
            result_id=result_id,
            verdict=serializer.validated_data["manual_classification"],
        )
        return _no_store(Response(_result_body(found, full=True)))


class AdDateOutcomeListView(APIView):
    @extend_schema(
        operation_id="ad_search_date_outcomes",
        responses={200: AdDateOutcomeListSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def get(self, request: Request, job_id: UUID) -> Response:
        wanted = [one for one in request.query_params.get("status", "").split(",") if one]
        found = results.date_outcomes(actor=_actor(request), job_id=job_id, statuses=wanted)[:500]
        return _no_store(
            Response(
                {
                    "results": [
                        {
                            "id": one.pk,
                            "channel": _shown(one.channel),
                            "day": one.day,
                            "status": one.status,
                            "messages_checked": one.messages_checked,
                            "ads_found": one.ads_found,
                            "possible_ads_found": one.possible_ads_found,
                        }
                        for one in found
                    ]
                }
            )
        )


# The form's own fields and boundaries, on top of the file.
_ENVELOPE_BYTES = 64 * 1024


class AdImportView(APIView):
    """Channels and their known days from an .xlsx or .csv file, or from a pasted
    table. Without `confirm` nothing is changed: the answer says what would be
    imported. The file is not kept: the browser sends it again to confirm."""

    parser_classes = [MultiPartParser]

    @extend_schema(
        operation_id="ad_search_import",
        request={"multipart/form-data": AdImportRequestSerializer},
        responses={200: AdImportSerializer, **_ERRORS},
        tags=["ad-search"],
    )
    def post(self, request: Request) -> Response:
        actor = _actor(request)
        services._require(actor)
        declared = request.META.get("CONTENT_LENGTH") or "0"
        if not declared.isdigit() or int(declared) > imports.MAX_UPLOAD_BYTES + _ENVELOPE_BYTES:
            raise imports.ImportFileError("file_too_large")
        serializer = AdImportRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        upload = data.get("file")
        if upload is not None:
            filename = upload.name or ""
            content = upload.read(imports.MAX_UPLOAD_BYTES + 1)
        elif data.get("text", "").strip():
            filename, content = "", data["text"].encode()
        else:
            raise DomainError("file_missing", "Choose a file or paste a table.")
        mapping = imports.Mapping(
            sheet=data.get("sheet") or None,
            has_header=data["has_header"],
            channel_col=data.get("channel_col"),
            date_col=data.get("date_col"),
            date_order=data.get("date_order"),
        )
        shown = imports.preview(actor=actor, filename=filename, data=content, mapping=mapping)
        done = None
        if data["confirm"]:
            done = imports.confirm(actor=actor, filename=filename, data=content, mapping=mapping)
        found = shown.analysis
        return Response(
            AdImportSerializer(
                {
                    "kind": shown.kind,
                    "sheets": shown.sheets,
                    "mapping": shown.mapping,
                    "headers": found.headers,
                    "total_rows": found.total_rows,
                    "valid_rows": found.valid_rows,
                    "duplicate_rows": found.duplicate_rows,
                    "invalid_rows": found.invalid_rows,
                    "unique_channels": found.unique_channels,
                    "unique_dates": found.unique_dates,
                    "needs_date_order": shown.needs_date_order,
                    "preview": found.preview,
                    "row_errors": found.errors,
                    "imported": done,
                }
            ).data
        )
