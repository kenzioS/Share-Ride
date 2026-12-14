"""JSON representations of bookings and reviews."""
from django.utils import timezone

from rides.models import Booking

from .base import iso


def review_to_dict(review):
    if review is None:
        return None
    return {
        "id": review.pk,
        "booking_id": review.booking_id,
        "rating": review.rating,
        "comment": review.comment,
        "created_at": iso(review.created_at),
    }


def booking_to_dict(booking: Booking) -> dict:
    trip = booking.trip
    review = getattr(booking, "review", None)
    now = timezone.now()

    return {
        "id": booking.pk,
        "status": booking.status,
        "seats": booking.seats,
        "total_price": str(booking.total_price),
        "pricing_plan": booking.pricing_plan,
        "created_at": iso(booking.created_at),
        "trip": {
            "id": trip.pk,
            "from_city": trip.from_city,
            "to_city": trip.to_city,
            "car_brand": trip.car_brand,
            "route": trip.route,
            "departure": iso(trip.departure),
            "price_per_seat": str(trip.price_per_seat),
            "status": trip.status,
            "driver": {
                "id": trip.driver_id,
                "name": str(trip.driver),
            },
        },
        "can_cancel": booking.status == Booking.Status.CONFIRMED
        and trip.departure > now,
        "can_review": booking.status == Booking.Status.CONFIRMED
        and trip.departure < now
        and review is None,
        "review": review_to_dict(review),
    }
