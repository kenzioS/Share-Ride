"""Small factory functions so tests stay short and readable."""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from accounts.models import User
from rides.models import Booking, Trip

PASSWORD = "pass12345"


def make_user(username="driver1", role=User.Role.DRIVER, **extra):
    return User.objects.create_user(username=username, password=PASSWORD, role=role, **extra)


def make_trip(driver=None, **overrides):
    """A valid upcoming trip. Pass keyword arguments to change any field."""
    values = {
        "from_city": "Bishkek",
        "to_city": "Cholpon-Ata",
        "car_brand": "Toyota Camry",
        "departure": timezone.now() + timedelta(days=2),
        "price_per_seat": Decimal("500.00"),
        "total_seats": 4,
    }
    values.update(overrides)
    if driver is None:  # reuse the default driver so several trips can share one
        driver = User.objects.filter(username="driver1").first() or make_user()
    return Trip.objects.create(driver=driver, **values)


def make_booking(trip, passenger, seats=1, status=Booking.Status.CONFIRMED):
    """Create a booking directly (without BookingService), so it also works for past trips."""
    return Booking.objects.create(
        trip=trip, passenger=passenger, seats=seats,
        total_price=trip.price_per_seat * seats, status=status,
    )
