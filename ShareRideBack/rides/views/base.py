"""Shared helpers for the JSON backend."""
import json

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.utils import timezone


def read_payload(request) -> dict:
    """Accept either a JSON body or a normal form post."""
    if request.content_type == "application/json":
        try:
            data = json.loads(request.body or b"{}")
        except json.JSONDecodeError:
            raise ValidationError("The request body is not valid JSON.")
        if not isinstance(data, dict):
            raise ValidationError("The request body must be a JSON object.")
        return data
    return request.POST.dict()


def error_response(error: ValidationError, status: int = 400) -> JsonResponse:
    """Turn a ValidationError into a stable JSON error shape."""
    if hasattr(error, "message_dict"):
        return JsonResponse({"errors": error.message_dict}, status=status)
    return JsonResponse({"errors": {"__all__": error.messages}}, status=status)


def not_found(detail: str) -> JsonResponse:
    return JsonResponse({"detail": detail}, status=404)


def iso(value):
    return timezone.localtime(value).isoformat() if value else None


class JsonLoginRequiredMixin(LoginRequiredMixin):
    """Like LoginRequiredMixin, but answers 401 JSON instead of redirecting."""

    def handle_no_permission(self):
        return JsonResponse({"detail": "Authentication required."}, status=401)


class PassengerOnlyMixin:
    """Booking and reviewing are passenger-only actions."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_passenger:
            return JsonResponse(
                {"detail": "Only passengers can book and review rides."}, status=403
            )
        return super().dispatch(request, *args, **kwargs)
