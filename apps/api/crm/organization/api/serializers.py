from typing import Any

from rest_framework import serializers


class PersonSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    crm_login = serializers.CharField()
    display_name = serializers.CharField()
    responsibility = serializers.CharField(allow_blank=True)
    is_active = serializers.BooleanField()


class MemberSerializer(PersonSerializer):
    is_primary = serializers.BooleanField()


class ManagerSerializer(PersonSerializer):
    is_designated = serializers.BooleanField()


class DepartmentSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    is_active = serializers.BooleanField()
    members = MemberSerializer(many=True)
    managers = ManagerSerializer(many=True)
    # Whether the viewer may add and remove this department's employees.
    can_edit_members = serializers.BooleanField()


class DepartmentListSerializer(serializers.Serializer[Any]):
    results = DepartmentSerializer(many=True)


class DepartmentCreateSerializer(serializers.Serializer[Any]):
    name = serializers.CharField(max_length=150, trim_whitespace=True)


class DepartmentUpdateSerializer(serializers.Serializer[Any]):
    name = serializers.CharField(max_length=150, trim_whitespace=True, required=False)
    is_active = serializers.BooleanField(required=False)


class MemberAddSerializer(serializers.Serializer[Any]):
    user_id = serializers.UUIDField()
    is_primary = serializers.BooleanField(required=False, default=False)


class ManagerAddSerializer(serializers.Serializer[Any]):
    user_id = serializers.UUIDField()
    is_designated = serializers.BooleanField(required=False, default=False)


class CompanyHeadSerializer(serializers.Serializer[Any]):
    title = serializers.CharField(allow_blank=True)
    user = PersonSerializer(allow_null=True)
    # D067: the other accounts standing at the top beside `user`.
    others = PersonSerializer(many=True)


class CompanyHeadAddSerializer(serializers.Serializer[Any]):
    user_id = serializers.UUIDField()


class StructureSerializer(serializers.Serializer[Any]):
    head = CompanyHeadSerializer()
    departments = DepartmentSerializer(many=True)
    unplaced = PersonSerializer(many=True)


class CompanyHeadUpdateSerializer(serializers.Serializer[Any]):
    title = serializers.CharField(
        max_length=150, allow_blank=True, trim_whitespace=True, required=False
    )
    user_id = serializers.UUIDField(allow_null=True, required=False)


class MemberCandidateSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    display_name = serializers.CharField()


class MemberCandidateListSerializer(serializers.Serializer[Any]):
    results = MemberCandidateSerializer(many=True)
