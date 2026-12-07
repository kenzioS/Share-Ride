"""Passenger-facing booking and review endpoints (JSON)."""
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views import View

from rides.forms import BookingForm, ReviewForm
from rides.models import Booking, Review, Trip
from rides.services import BookingService, ReviewService

from .base import (
    JsonLoginRequiredMixin,
    PassengerOnlyMixin,
    error_response,
    not_found,
    read_payload,
)
from .serializers import booking_to_dict, review_to_dict


class BookingListView(PassengerOnlyMixin, JsonLoginRequiredMixin, View):
    """GET /api/bookings/ -- the logged-in passenger's bookings."""

    def get(self, request):
        bookings = (
            Booking.objects.filter(passenger=request.user)
            .select_related("trip", "trip__driver", "review")
            .order_by("-created_at")
        )
        return JsonResponse({"bookings": [booking_to_dict(b) for b in bookings]})


class BookingCreateView(PassengerOnlyMixin, JsonLoginRequiredMixin, View):
    """POST /api/trips/<trip_id>/bookings/ -- book seats on a trip."""

    def post(self, request, trip_id):
        try:
            payload = read_payload(request)
        except ValidationError as exc:
            return error_response(exc)

        form = BookingForm(payload)
        if not form.is_valid():
            return JsonResponse({"errors": form.errors.get_json_data()}, status=400)

        try:
            trip = Trip.objects.select_related("driver").get(pk=trip_id)
        except Trip.DoesNotExist:
            return not_found("Trip not found.")

        try:
            booking = BookingService.book(
                trip=trip,
                passenger=request.user,
                seats=form.cleaned_data["seats"],
            )
        except ValidationError as exc:
            return error_response(exc)

        booking = (
            Booking.objects.select_related("trip", "trip__driver")
            .get(pk=booking.pk)
        )
        return JsonResponse({"booking": booking_to_dict(booking)}, status=201)


class BookingCancelView(PassengerOnlyMixin, JsonLoginRequiredMixin, View):
    """POST /api/bookings/<booking_id>/cancel/ -- cancel my booking."""

    def post(self, request, booking_id):
        try:
            booking = Booking.objects.select_related("trip").get(
                pk=booking_id, passenger=request.user
            )
        except Booking.DoesNotExist:
            return not_found("Booking not found.")

        try:
            booking = BookingService.cancel(booking=booking, passenger=request.user)
        except ValidationError as exc:
            return error_response(exc)

        booking = (
            Booking.objects.select_related("trip", "trip__driver", "review")
            .get(pk=booking.pk)
        )
        return JsonResponse({"booking": booking_to_dict(booking)})


class ReviewCreateView(PassengerOnlyMixin, JsonLoginRequiredMixin, View):
    """POST /api/bookings/<booking_id>/review/ -- review a finished ride."""

    def post(self, request, booking_id):
        try:
            payload = read_payload(request)
        except ValidationError as exc:
            return error_response(exc)

        form = ReviewForm(payload)
        if not form.is_valid():
            return JsonResponse({"errors": form.errors.get_json_data()}, status=400)

        try:
            booking = Booking.objects.select_related("trip").get(
                pk=booking_id, passenger=request.user
            )
        except Booking.DoesNotExist:
            return not_found("Booking not found.")

        try:
            review = ReviewService.create(
                booking=booking,
                passenger=request.user,
                rating=form.cleaned_data["rating"],
                comment=form.cleaned_data["comment"],
            )
        except ValidationError as exc:
            return error_response(exc)

        return JsonResponse({"review": review_to_dict(review)}, status=201)


class TripReviewListView(JsonLoginRequiredMixin, View):
    """GET /api/trips/<trip_id>/reviews/ -- reviews left for one trip."""

    def get(self, request, trip_id):
        if not Trip.objects.filter(pk=trip_id).exists():
            return not_found("Trip not found.")

        reviews = Review.objects.filter(booking__trip_id=trip_id).select_related(
            "booking"
        )
        return JsonResponse({"reviews": [review_to_dict(r) for r in reviews]})
