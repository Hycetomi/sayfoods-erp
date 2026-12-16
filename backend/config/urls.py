from django.contrib import admin
from django.db import connection
from django.urls import include, path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from core.serializers import SayfoodsTokenObtainPairSerializer


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()

    import weasyprint

    return Response(
        {
            "status": "ok",
            "database": "connected",
            "weasyprint_version": weasyprint.__version__,
        }
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path(
        "api/auth/token/",
        TokenObtainPairView.as_view(serializer_class=SayfoodsTokenObtainPairSerializer),
        name="token-obtain-pair",
    ),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("api/core/", include("core.urls")),
    path("api/inventory/", include("inventory.urls")),
    path("api/operations/", include("operations.urls")),
    path("api/sales/", include("sales.urls")),
    path("api/finance/", include("finance.urls")),
]
