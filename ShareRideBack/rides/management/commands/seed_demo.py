"""Fill the database with demo data for development and the presentation.

    python manage.py seed_demo            create demo data (does nothing if it already exists)
    python manage.py seed_demo --reset    delete the demo users (and their trips) and create them again

v2: users, upcoming trips with bookings (one trip is FULL), past trips with reviews (so ratings show).
This command never imports the booking services, so it keeps working while they change.
"""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from rides.models import Booking, Review, Trip

DEMO_PASSWORD = "demo12345"
ADMIN_USERNAME, ADMIN_PASSWORD = "admin", "admin12345"

DRIVERS = {"aibek": "+996 700 111 222", "nurlan": "+996 555 333 444"}
DRIVER_CAR_BRANDS = {"aibek": "Toyota Camry", "nurlan": "Honda CR-V"}
PASSENGERS = {"aigerim": "+996 700 555 666", "bektur": "+996 777 888 999", "cholpon": "+996 500 123 456"}

# (driver, from, to, car brand, days from today, hour, minute, price per seat, seats)
UPCOMING_TRIPS = [
    ("aibek", "Bishkek", "Cholpon-Ata", "Toyota Camry", 1, 9, 0, 500, 4),
    ("aibek", "Bishkek", "Karakol", "Toyota Camry", 3, 7, 30, 900, 3),
    ("nurlan", "Bishkek", "Naryn", "Honda CR-V", 2, 8, 0, 700, 4),
    ("nurlan", "Osh", "Jalal-Abad", "Honda CR-V", 4, 10, 0, 250, 3),
    ("aibek", "Bishkek", "Talas", "Toyota Camry", 6, 6, 0, 600, 4),
]

# (index in UPCOMING_TRIPS, passenger, seats, status)
UPCOMING_BOOKINGS = [
    (0, "aigerim", 1, "confirmed"),
    (2, "bektur", 2, "confirmed"),
    (3, "aigerim", 1, "confirmed"),  # Osh -> Jalal-Abad has 3 seats and gets 3 bookings: FULL
    (3, "bektur", 1, "confirmed"),
    (3, "cholpon", 1, "confirmed"),
    (1, "cholpon", 1, "cancelled"),  # a cancelled booking: its seat is free again
    (4, "cholpon", 3, "confirmed"),  # 3 seats at once: the group discount applies
]

# Past trips whose passengers left a review, so driver ratings are visible.
# (driver, from, to, car brand, days ago, hour, price, seats, [(passenger, seats, stars, comment), ...])
PAST_TRIPS = [
    ("aibek", "Bishkek", "Cholpon-Ata", "Toyota Camry", 10, 9, 500, 4, [
        ("aigerim", 1, 5, "Punctual and very friendly."),
        ("bektur", 2, 5, "Clean car, safe driving."),
        ("cholpon", 1, 4, "Good trip, a little late leaving."),
    ]),
    ("nurlan", "Bishkek", "Osh", "Honda CR-V", 7, 6, 1500, 3, [
        ("aigerim", 1, 4, "Long ride but comfortable."),
        ("bektur", 1, 3, "OK, the music was too loud."),
    ]),
]

# Demo prices only. The real rule lives in the pricing code; the seed keeps its own copy on purpose.
GROUP_MIN_SEATS, GROUP_DISCOUNT = 3, Decimal("0.10")


def at(days_from_today, hour, minute=0):
    """A local date and time N days from today (negative = in the past) at the given clock time."""
    moment = timezone.localtime() + timedelta(days=days_from_today)
    return moment.replace(hour=hour, minute=minute, second=0, microsecond=0)


def price_for(trip, seats):
    full = trip.price_per_seat * seats
    if seats >= GROUP_MIN_SEATS:
        return (full * (1 - GROUP_DISCOUNT)).quantize(Decimal("0.01")), "Group discount"
    return full, "Standard price"


def book(trip, passenger, seats, status=Booking.Status.CONFIRMED):
    total, plan = price_for(trip, seats)
    return Booking.objects.create(
        trip=trip, passenger=passenger, seats=seats, total_price=total, pricing_plan=plan, status=status
    )


class Command(BaseCommand):
    help = "Create demo users, trips, bookings and reviews."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo users and recreate them.")

    def handle(self, *args, **options):
        demo_names = [*DRIVERS, *PASSENGERS]
        if options["reset"]:
            User.objects.filter(username__in=demo_names).delete()  # trips, bookings and reviews go with them
        elif User.objects.filter(username__in=demo_names).exists():
            self.stdout.write("Demo data already exists. Use --reset to recreate it.")
            return

        users = self._create_users()
        self._create_past_trips_with_reviews(users)
        self._create_upcoming_trips_with_bookings(users)

        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"  Drivers: {', '.join(DRIVERS)}   Passengers: {', '.join(PASSENGERS)}   Password: {DEMO_PASSWORD}")
        self.stdout.write(f"  Admin: {ADMIN_USERNAME} / {ADMIN_PASSWORD}")

    def _create_users(self):
        users = {}
        for name, phone in DRIVERS.items():
            users[name] = User.objects.create_user(
                name,
                f"{name}@example.com",
                DEMO_PASSWORD,
                role=User.Role.DRIVER,
                phone=phone,
                car_brand=DRIVER_CAR_BRANDS[name],
            )
        for name, phone in PASSENGERS.items():
            users[name] = User.objects.create_user(
                name, f"{name}@example.com", DEMO_PASSWORD, role=User.Role.PASSENGER, phone=phone
            )
        if not User.objects.filter(username=ADMIN_USERNAME).exists():
            User.objects.create_superuser(ADMIN_USERNAME, "admin@example.com", ADMIN_PASSWORD)
        return users

    def _create_past_trips_with_reviews(self, users):
        for driver, from_city, to_city, car_brand, days_ago, hour, price, seats, reviews in PAST_TRIPS:
            trip = Trip.objects.create(
                driver=users[driver], from_city=from_city, to_city=to_city, car_brand=car_brand,
                departure=at(-days_ago, hour), price_per_seat=price, total_seats=seats,
            )
            for passenger, booked, stars, comment in reviews:
                Review.objects.create(booking=book(trip, users[passenger], booked), rating=stars, comment=comment)

    def _create_upcoming_trips_with_bookings(self, users):
        trips = [
            Trip.objects.create(
                driver=users[driver], from_city=from_city, to_city=to_city, car_brand=car_brand,
                departure=at(days, hour, minute), price_per_seat=price, total_seats=seats,
            )
            for driver, from_city, to_city, car_brand, days, hour, minute, price, seats in UPCOMING_TRIPS
        ]
        for index, passenger, seats, status in UPCOMING_BOOKINGS:
            book(trips[index], users[passenger], seats, status)
