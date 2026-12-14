"""Business rules for passenger bookings and reviews.

Views are thin: they parse input, check who is asking, and call these services.
The rules live here so the same code can be reused by forms, the admin, a
management command or an API endpoint without being duplicated.

Every method raises django.core.exceptions.ValidationError when a rule is
broken. Field-keyed messages are used where possible, so callers can show the
error next to the right input.
"""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from rides.models import Booking, Review, Trip

# One passenger booking a group of seats pays 10% less for the whole booking.
GROUP_MIN_SEATS = 3
GROUP_DISCOUNT = Decimal("0.10")
GROUP_PRICING_PLAN = "Group discount"
STANDARD_PRICING_PLAN = "Standard price"


class BookingService:
    """Book or cancel seats on a trip on behalf of a passenger."""

    @staticmethod
    def book(*, trip: Trip, passenger, seats: int) -> Booking:
        """Reserve `seats` seats on `trip` for `passenger`.

        The trip row is locked while we read the free-seat count and insert the
        booking, so two passengers cannot grab the same last seat at the same
        time. (SQLite ignores select_for_update, but PostgreSQL/MySQL honour it.)
        """
        seats = BookingService._valid_seats(seats)

        with transaction.atomic():
            # Re-read the trip under the lock instead of trusting the caller's
            # possibly stale object.
            trip = Trip.objects.select_for_update().get(pk=trip.pk)

            if trip.driver_id == passenger.pk:
                raise ValidationError("You cannot book a seat on your own trip.")
            if trip.is_cancelled:
                raise ValidationError("This trip has been cancelled.")
            if trip.departure <= timezone.now():
                raise ValidationError("This trip has already departed.")

            already_booked = Booking.objects.filter(
                trip=trip,
                passenger=passenger,
                status=Booking.Status.CONFIRMED,
            ).exists()
            if already_booked:
                raise ValidationError(
                    "You already have a booking on this trip. "
                    "Cancel it before booking again."
                )

            free_seats = trip.free_seats
            if seats > free_seats:
                raise ValidationError(
                    {"seats": f"Only {free_seats} seat(s) are still available."}
                )

            total_price = trip.price_per_seat * seats
            pricing_plan = STANDARD_PRICING_PLAN
            if seats >= GROUP_MIN_SEATS:
                total_price = (total_price * (1 - GROUP_DISCOUNT)).quantize(Decimal("0.01"))
                pricing_plan = GROUP_PRICING_PLAN

            return Booking.objects.create(
                trip=trip,
                passenger=passenger,
                seats=seats,
                total_price=total_price,
                pricing_plan=pricing_plan,
            )

    @staticmethod
    def cancel(*, booking: Booking, passenger) -> Booking:
        """Cancel a passenger's confirmed booking and give the seats back."""
        with transaction.atomic():
            booking = Booking.objects.select_for_update().select_related("trip").get(
                pk=booking.pk
            )

            if booking.passenger_id != passenger.pk:
                raise ValidationError("You can only cancel your own booking.")
            if booking.status == Booking.Status.CANCELLED:
                raise ValidationError("This booking is already cancelled.")
            if booking.trip.departure <= timezone.now():
                raise ValidationError(
                    "This ride has already departed, so it can no longer be cancelled."
                )

            booking.status = Booking.Status.CANCELLED
            booking.save(update_fields=["status", "updated_at"])
            return booking

    @staticmethod
    def _valid_seats(seats: int) -> int:
        try:
            seats = int(seats)
        except (TypeError, ValueError):
            raise ValidationError({"seats": "Please enter a whole number of seats."})
        if seats < 1:
            raise ValidationError({"seats": "You must book at least one seat."})
        return seats


class ReviewService:
    """Create the single review a passenger may leave for a completed ride."""

    @staticmethod
    def create(*, booking: Booking, passenger, rating, comment: str = "") -> Review:
        booking = Booking.objects.select_related("trip").get(pk=booking.pk)

        if booking.passenger_id != passenger.pk:
            raise ValidationError("You can only review your own ride.")
        if booking.status != Booking.Status.CONFIRMED:
            raise ValidationError("A cancelled booking cannot be reviewed.")
        if booking.trip.departure >= timezone.now():
            raise ValidationError("You can review a ride only after it has finished.")
        if Review.objects.filter(booking=booking).exists():
            raise ValidationError("You have already reviewed this ride.")

        rating = ReviewService._valid_rating(rating)

        return Review.objects.create(
            booking=booking,
            rating=rating,
            comment=(comment or "").strip(),
        )

    @staticmethod
    def _valid_rating(rating) -> int:
        try:
            rating = int(rating)
        except (TypeError, ValueError):
            raise ValidationError({"rating": "Rating must be a whole number from 1 to 5."})
        if not 1 <= rating <= 5:
            raise ValidationError({"rating": "Rating must be between 1 and 5."})
        return rating
