from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.models import Location, Notification, StaffProfile, User


class SayfoodsTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Embed role and assigned_location_id claims in JWT tokens (SRD §8)."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["role"] = user.role
        token["assigned_location_id"] = (
            str(user.assigned_location.id) if user.assigned_location else None
        )
        token["assigned_location_code"] = (
            user.assigned_location.code if user.assigned_location else None
        )
        return token


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = [
            "id",
            "name",
            "code",
            "address",
            "can_repackage",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class UserSerializer(serializers.ModelSerializer):
    assigned_location_name = serializers.CharField(
        source="assigned_location.name", read_only=True, default=None
    )
    assigned_location_code = serializers.CharField(
        source="assigned_location.code", read_only=True, default=None
    )
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "role_display",
            "assigned_location",
            "assigned_location_name",
            "assigned_location_code",
            "phone",
            "is_active",
        ]
        read_only_fields = ["id"]


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "password",
            "first_name",
            "last_name",
            "role",
            "assigned_location",
            "phone",
            "is_active",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        role = attrs.get("role", User.Role.BRANCH_SALES_REP)
        assigned_location = attrs.get("assigned_location")
        if role == User.Role.BRANCH_SALES_REP and assigned_location is None:
            raise serializers.ValidationError(
                {"assigned_location": "Branch Sales Reps must be assigned to a branch location."}
            )
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class StaffProfileSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True, default=None)

    class Meta:
        model = StaffProfile
        fields = [
            "id",
            "user",
            "username",
            "location",
            "location_name",
            "full_name",
            "job_title",
            "phone",
            "email",
            "address",
            "date_of_birth",
            "guarantor_name",
            "guarantor_phone",
            "guarantor_address",
            "hire_date",
            "employment_status",
            "base_salary",
            "bank_name",
            "bank_account_number",
            "bank_account_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "recipient",
            "notification_type",
            "title",
            "message",
            "reference_id",
            "is_read",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "recipient",
            "notification_type",
            "title",
            "message",
            "reference_id",
            "created_at",
        ]
