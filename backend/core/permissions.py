from typing import cast

from rest_framework import permissions

from .models import User


def get_authenticated_user(request) -> User:
    """Return the authenticated request user typed as core.models.User."""
    return cast(User, request.user)


class IsAdminRole(permissions.BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        user = get_authenticated_user(request)
        return bool(user.role == User.Role.ADMIN or user.is_superuser)


class IsHQManagerOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        user = get_authenticated_user(request)
        return bool(
            user.role in (User.Role.ADMIN, User.Role.HQ_MANAGER)
            or user.is_superuser
        )


def scope_queryset_by_location(queryset, user: User, location_field="location"):
    """Enforce server-side branch isolation for Branch Sales Reps."""
    if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.HQ_MANAGER):
        return queryset
    if user.assigned_location is None:
        return queryset.none()
    return queryset.filter(**{f"{location_field}_id": user.assigned_location.id})
