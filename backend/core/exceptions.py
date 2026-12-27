from django.db import IntegrityError
from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def erp_exception_handler(exc, context):
    """Translate DB integrity & protected-FK errors into clean HTTP 400/409 responses."""
    response = exception_handler(exc, context)
    if response is not None:
        return response

    if isinstance(exc, ProtectedError):
        return Response(
            {
                "detail": (
                    "This record cannot be deleted because it is referenced by existing "
                    "financial or inventory records. Deactivate it instead."
                )
            },
            status=status.HTTP_409_CONFLICT,
        )

    if isinstance(exc, IntegrityError):
        return Response(
            {"detail": "A record with this unique code or constraint already exists."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return None
