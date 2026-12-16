from typing import cast

from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from core.models import Location, Notification, StaffProfile, User
from core.permissions import IsAdminRole, IsHQManagerOrAdmin, get_authenticated_user
from core.serializers import (
    LocationSerializer,
    NotificationSerializer,
    StaffProfileSerializer,
    UserCreateSerializer,
    UserSerializer,
)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def current_user_view(request):
    return Response(UserSerializer(request.user).data)


class LocationViewSet(viewsets.ModelViewSet):
    serializer_class = LocationSerializer
    filterset_fields = ["can_repackage", "is_active"]
    search_fields = ["name", "code"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.IsAuthenticated()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = Location.objects.all()
        user = get_authenticated_user(self.request)
        if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.HQ_MANAGER):
            return qs
        if user.assigned_location is None:
            return qs.none()
        return qs.filter(id=user.assigned_location.id)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.select_related("assigned_location").all()
    permission_classes = [IsAdminRole]
    filterset_fields = ["role", "assigned_location", "is_active"]
    search_fields = ["username", "email", "first_name", "last_name"]

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        return UserSerializer


class StaffProfileViewSet(viewsets.ModelViewSet):
    queryset = StaffProfile.objects.select_related("location", "user").all()
    serializer_class = StaffProfileSerializer
    filterset_fields = ["location", "employment_status"]
    search_fields = ["full_name", "job_title", "phone"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsHQManagerOrAdmin()]
        return [IsAdminRole()]


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["notification_type", "is_read"]

    def get_queryset(self):
        return Notification.objects.filter(recipient=get_authenticated_user(self.request))

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request, pk=None):
        notification = cast(Notification, self.get_object())
        notification.is_read = True
        notification.save(update_fields=["is_read", "updated_at"])
        return Response(NotificationSerializer(notification).data)

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request):
        updated = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({"marked_read": updated}, status=status.HTTP_200_OK)
