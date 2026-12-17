"""Business operations on a whole trip (the driver's side).

ENCAPSULATION: the rules for cancelling and deleting a trip live here, in one
class, not in the views. A view only calls TripService.cancel(...) and shows the
message, so the same rules apply from any page, test or command.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from rides.models import Booking, Trip
from rides.notifications import (
    create_trip_cancelled_notifications,
    notify_safely,
)


class TripService:
    """Cancel or delete a trip on behalf of its driver."""

    @staticmethod
    def cancel(*, trip: Trip, driver) -> int:
        """Cancel the trip AND all its confirmed bookings in one transaction.

        Returns how many bookings were cancelled. Either everything is cancelled
        or nothing is, so a trip can never be cancelled while its passengers
        still hold seats.
        """
        with transaction.atomic():
            trip = Trip.objects.select_for_update().get(pk=trip.pk)
            TripService._require_owner(trip, driver)

            if trip.is_cancelled:
                raise ValidationError("This trip is already cancelled.")
            if trip.departure <= timezone.now():
                raise ValidationError("This trip has already departed, so it cannot be cancelled.")

            confirmed = trip.bookings.filter(status=Booking.Status.CONFIRMED)
            passengers = [booking.passenger for booking in confirmed.select_related("passenger")]

            trip.status = Trip.Status.CANCELLED
            trip.save(update_fields=["status", "updated_at"])
            cancelled = confirmed.update(status=Booking.Status.CANCELLED, updated_at=timezone.now())

        notify_safely("trip_cancelled", trip, passengers)  # only after everything is saved
        create_trip_cancelled_notifications(trip, passengers)
        return cancelled
          

    @staticmethod
    def delete(*, trip: Trip, driver) -> None:
        """Delete a trip that nobody ever booked. Otherwise it must be cancelled."""
        with transaction.atomic():
            trip = Trip.objects.select_for_update().get(pk=trip.pk)
            TripService._require_owner(trip, driver)

            if trip.bookings.exists():
                raise ValidationError(
                    "This trip has bookings, so it cannot be deleted. Cancel it instead."
                )
            trip.delete()

    @staticmethod
    def _require_owner(trip: Trip, driver) -> None:
        if trip.driver_id != driver.pk:
            raise ValidationError("Only the driver of this trip can do that.")
