from typing import Any, cast
from uuid import UUID

from django.http import Http404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from crm.common.actors import Actor
from crm.common.exceptions import DomainError
from crm.identity.api.serializers import ErrorSerializer
from crm.identity.models import User
from crm.organization import services
from crm.organization.api.serializers import (
    CompanyHeadAddSerializer,
    CompanyHeadSerializer,
    CompanyHeadUpdateSerializer,
    DepartmentCreateSerializer,
    DepartmentListSerializer,
    DepartmentSerializer,
    DepartmentUpdateSerializer,
    ManagerAddSerializer,
    MemberAddSerializer,
    MemberCandidateListSerializer,
    StructureSerializer,
)
from crm.organization.models import CompanyHead, Department

# Every view needs a session (the API default). What the signed-in user may see
# or change is decided by the domain services.

_ERRORS = {400: ErrorSerializer, 403: ErrorSerializer, 404: ErrorSerializer}


def _actor(request: Request) -> Actor:
    return Actor.for_user(cast(User, request.user))


def _person(user: User) -> dict[str, Any]:
    return {
        "id": user.pk,
        "crm_login": user.crm_login,
        "display_name": user.display_name,
        "responsibility": user.responsibility,
        "is_active": user.is_active,
    }


def _body(department: Department, actor: Actor) -> dict[str, Any]:
    members = department.memberships.select_related("user").order_by("user__display_name")
    managers = department.managers.select_related("user").order_by("user__display_name")
    return {
        "id": department.pk,
        "name": department.name,
        "is_active": department.is_active,
        "members": [{**_person(m.user), "is_primary": m.is_primary} for m in members],
        "managers": [{**_person(m.user), "is_designated": m.is_designated} for m in managers],
        "can_edit_members": department.is_active
        and services.can_edit_members(actor, department.pk),
    }


def _visible(actor: Actor, department_id: UUID) -> Department:
    # Reading rights first: an ID outside the actor's reach does not exist for them.
    department = services.visible_departments(actor=actor).filter(pk=department_id).first()
    if department is None:
        raise Http404
    return department


def _respond(actor: Actor, department_id: UUID, code: int = status.HTTP_200_OK) -> Response:
    response = Response(_body(_visible(actor, department_id), actor), status=code)
    response["Cache-Control"] = "no-store"
    return response


class DepartmentCollectionView(APIView):
    @extend_schema(
        operation_id="departments_list",
        responses={200: DepartmentListSerializer, 403: ErrorSerializer},
        tags=["departments"],
    )
    def get(self, request: Request) -> Response:
        actor = _actor(request)
        departments = services.visible_departments(actor=actor)
        response = Response({"results": [_body(department, actor) for department in departments]})
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(
        operation_id="departments_create",
        request=DepartmentCreateSerializer,
        responses={201: DepartmentSerializer, 400: ErrorSerializer, 403: ErrorSerializer},
        tags=["departments"],
    )
    def post(self, request: Request) -> Response:
        serializer = DepartmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        actor = _actor(request)
        department = services.create_department(actor=actor, name=serializer.validated_data["name"])
        return _respond(actor, department.pk, status.HTTP_201_CREATED)


class DepartmentView(APIView):
    @extend_schema(
        operation_id="departments_update",
        request=DepartmentUpdateSerializer,
        responses={200: DepartmentSerializer, **_ERRORS},
        tags=["departments"],
    )
    def patch(self, request: Request, department_id: UUID) -> Response:
        serializer = DepartmentUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        actor = _actor(request)
        _visible(actor, department_id)
        data = serializer.validated_data
        if "name" in data:
            services.rename_department(actor=actor, department_id=department_id, name=data["name"])
        if "is_active" in data:
            services.set_department_active(
                actor=actor, department_id=department_id, active=data["is_active"]
            )
        return _respond(actor, department_id)

    @extend_schema(
        operation_id="departments_delete",
        parameters=[
            OpenApiParameter(
                "transfer_to",
                OpenApiTypes.UUID,
                description="The department that takes over the tasks and projects.",
            )
        ],
        responses={204: None, **_ERRORS},
        tags=["departments"],
    )
    def delete(self, request: Request, department_id: UUID) -> Response:
        actor = _actor(request)
        _visible(actor, department_id)
        raw = request.query_params.get("transfer_to")
        try:
            transfer_to = UUID(raw) if raw else None
        except ValueError as error:
            raise DomainError("invalid_transfer", "No such department to transfer to.") from error
        services.delete_department(
            actor=actor, department_id=department_id, transfer_to=transfer_to
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class DepartmentMembersView(APIView):
    @extend_schema(
        operation_id="departments_add_member",
        request=MemberAddSerializer,
        responses={200: DepartmentSerializer, **_ERRORS},
        tags=["departments"],
    )
    def post(self, request: Request, department_id: UUID) -> Response:
        serializer = MemberAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        actor = _actor(request)
        _visible(actor, department_id)
        user_id = serializer.validated_data["user_id"]
        services.add_member(actor=actor, department_id=department_id, user_id=user_id)
        if serializer.validated_data["is_primary"]:
            services.set_primary_department(
                actor=actor, user_id=user_id, department_id=department_id
            )
        return _respond(actor, department_id)


class MemberCandidatesView(APIView):
    """Whom the viewer may add to a department they fill (D055): names only."""

    @extend_schema(
        operation_id="department_candidates",
        responses={200: MemberCandidateListSerializer, 403: ErrorSerializer},
        tags=["departments"],
    )
    def get(self, request: Request) -> Response:
        found = services.member_candidates(actor=_actor(request))
        response = Response(
            {"results": [{"id": one.pk, "display_name": one.display_name} for one in found]}
        )
        response["Cache-Control"] = "no-store"
        return response


class DepartmentMemberView(APIView):
    @extend_schema(
        operation_id="departments_remove_member",
        responses={200: DepartmentSerializer, **_ERRORS},
        tags=["departments"],
    )
    def delete(self, request: Request, department_id: UUID, user_id: UUID) -> Response:
        actor = _actor(request)
        _visible(actor, department_id)
        services.remove_member(actor=actor, department_id=department_id, user_id=user_id)
        return _respond(actor, department_id)


class DepartmentManagersView(APIView):
    @extend_schema(
        operation_id="departments_add_manager",
        request=ManagerAddSerializer,
        responses={200: DepartmentSerializer, **_ERRORS},
        tags=["departments"],
    )
    def post(self, request: Request, department_id: UUID) -> Response:
        serializer = ManagerAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        actor = _actor(request)
        _visible(actor, department_id)
        services.add_manager(
            actor=actor,
            department_id=department_id,
            user_id=serializer.validated_data["user_id"],
            designated=serializer.validated_data["is_designated"],
        )
        return _respond(actor, department_id)


class DepartmentManagerView(APIView):
    @extend_schema(
        operation_id="departments_remove_manager",
        responses={200: DepartmentSerializer, **_ERRORS},
        tags=["departments"],
    )
    def delete(self, request: Request, department_id: UUID, user_id: UUID) -> Response:
        actor = _actor(request)
        _visible(actor, department_id)
        services.remove_manager(actor=actor, department_id=department_id, user_id=user_id)
        return _respond(actor, department_id)


def _head_body(head: CompanyHead) -> dict[str, Any]:
    return {
        "title": head.title,
        "user": _person(head.user) if head.user else None,
        "others": [_person(user) for user in services.co_heads()],
    }


class StructureView(APIView):
    """The whole company structure, read-only, for every employee (D044)."""

    @extend_schema(
        operation_id="structure",
        responses={200: StructureSerializer, 403: ErrorSerializer},
        tags=["departments"],
    )
    def get(self, request: Request) -> Response:
        actor = _actor(request)
        found = services.structure(actor=actor)
        response = Response(
            {
                "head": _head_body(found.head),
                "departments": [_body(department, actor) for department in found.departments],
                "unplaced": [_person(user) for user in found.unplaced],
            }
        )
        response["Cache-Control"] = "no-store"
        return response


def _head_response(head: CompanyHead) -> Response:
    response = Response(_head_body(head))
    response["Cache-Control"] = "no-store"
    return response


class CompanyHeadView(APIView):
    """The top of the company structure: a caption and, optionally, an account."""

    @extend_schema(
        operation_id="structure_head",
        responses={200: CompanyHeadSerializer, 403: ErrorSerializer},
        tags=["departments"],
    )
    def get(self, request: Request) -> Response:
        return _head_response(services.company_head(actor=_actor(request)))

    @extend_schema(
        operation_id="structure_head_update",
        request=CompanyHeadUpdateSerializer,
        responses={200: CompanyHeadSerializer, 400: ErrorSerializer, 403: ErrorSerializer},
        tags=["departments"],
    )
    def patch(self, request: Request) -> Response:
        serializer = CompanyHeadUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        head = services.set_company_head(
            actor=_actor(request),
            title=data.get("title", services.KEEP),
            user_id=data.get("user_id", services.KEEP),
        )
        return _head_response(head)


_HEAD_ERRORS = {400: ErrorSerializer, 403: ErrorSerializer, 404: ErrorSerializer}


class CompanyHeadsView(APIView):
    """D067: one more account at the top of the company."""

    @extend_schema(
        operation_id="structure_head_add",
        request=CompanyHeadAddSerializer,
        responses={200: CompanyHeadSerializer, **_HEAD_ERRORS},
        tags=["departments"],
    )
    def post(self, request: Request) -> Response:
        serializer = CompanyHeadAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        head = services.add_company_head(
            actor=_actor(request), user_id=serializer.validated_data["user_id"]
        )
        return _head_response(head)


class CompanyHeadOtherView(APIView):
    @extend_schema(
        operation_id="structure_head_remove",
        responses={200: CompanyHeadSerializer, **_HEAD_ERRORS},
        tags=["departments"],
    )
    def delete(self, request: Request, user_id: UUID) -> Response:
        head = services.remove_company_head(actor=_actor(request), user_id=user_id)
        return _head_response(head)
