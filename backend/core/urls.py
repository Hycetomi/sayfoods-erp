from django.urls import include, path
from rest_framework.routers import DefaultRouter

from core.views import (
    LocationViewSet,
    NotificationViewSet,
    StaffProfileViewSet,
    UserViewSet,
    current_user_view,
    dashboard_summary_view,
)

app_name = "core"

router = DefaultRouter()
router.register("locations", LocationViewSet, basename="location")
router.register("users", UserViewSet, basename="user")
router.register("staff", StaffProfileViewSet, basename="staff")
router.register("notifications", NotificationViewSet, basename="notification")

urlpatterns = [
    path("me/", current_user_view, name="current-user"),
    path("dashboard-summary/", dashboard_summary_view, name="dashboard-summary"),
    path("", include(router.urls)),
]
