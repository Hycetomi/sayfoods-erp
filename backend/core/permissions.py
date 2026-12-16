from rest_framework import permissions

from .models import User


class IsAdminRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.role == User.Role.ADMIN or request.user.is_superuser)
        )


class IsHQManagerOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                request.user.role in (User.Role.ADMIN, User.Role.HQ_MANAGER)
                or request.user.is_superuser
            )
        )


def scope_queryset_by_location(queryset, user, location_field="location"):
    """Enforce server-side branch isolation for Branch Sales Reps."""
    if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.HQ_MANAGER):
        return queryset
    if user.assigned_location_id is None:
        return queryset.none()
    return queryset.filter(**{f"{location_field}_id": user.assigned_location_id})
