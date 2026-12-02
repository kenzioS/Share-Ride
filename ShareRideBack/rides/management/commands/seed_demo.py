"""Fill the database with demo data for development and the presentation.

    python manage.py seed_demo            create demo data (does nothing if it already exists)
    python manage.py seed_demo --reset    delete the demo users (and their trips) and create them again

v1: 2 drivers, 3 passengers, an admin and a few upcoming trips (the pages need trips to show).
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from rides.models import Trip

DEMO_PASSWORD = "demo12345"
ADMIN_USERNAME, ADMIN_PASSWORD = "admin", "admin12345"

DRIVERS = {"aibek": "+996 700 111 222", "nurlan": "+996 555 333 444"}
PASSENGERS = {"aigerim": "+996 700 555 666", "bektur": "+996 777 888 999", "cholpon": "+996 500 123 456"}

# (driver, from, to, days from today, hour, minute, price per seat, seats)
UPCOMING_TRIPS = [
    ("aibek", "Bishkek", "Cholpon-Ata", 1, 9, 0, 500, 4),
    ("aibek", "Bishkek", "Karakol", 3, 7, 30, 900, 3),
    ("nurlan", "Bishkek", "Naryn", 2, 8, 0, 700, 4),
    ("nurlan", "Osh", "Jalal-Abad", 4, 10, 0, 250, 3),
    ("aibek", "Bishkek", "Talas", 6, 6, 0, 600, 4),
]


def at(days_from_today, hour, minute):
    """A local date and time N days from today at the given clock time."""
    moment = timezone.localtime() + timedelta(days=days_from_today)
    return moment.replace(hour=hour, minute=minute, second=0, microsecond=0)


class Command(BaseCommand):
    help = "Create demo users and trips."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo users and recreate them.")

    def handle(self, *args, **options):
        demo_names = [*DRIVERS, *PASSENGERS]
        if options["reset"]:
            User.objects.filter(username__in=demo_names).delete()  # their trips are deleted with them
        elif User.objects.filter(username__in=demo_names).exists():
            self.stdout.write("Demo data already exists. Use --reset to recreate it.")
            return

        users = {}
        for name, phone in DRIVERS.items():
            users[name] = User.objects.create_user(
                name, f"{name}@example.com", DEMO_PASSWORD, role=User.Role.DRIVER, phone=phone
            )
        for name, phone in PASSENGERS.items():
            users[name] = User.objects.create_user(
                name, f"{name}@example.com", DEMO_PASSWORD, role=User.Role.PASSENGER, phone=phone
            )
        if not User.objects.filter(username=ADMIN_USERNAME).exists():
            User.objects.create_superuser(ADMIN_USERNAME, "admin@example.com", ADMIN_PASSWORD)

        for driver, from_city, to_city, days, hour, minute, price, seats in UPCOMING_TRIPS:
            Trip.objects.create(
                driver=users[driver], from_city=from_city, to_city=to_city,
                departure=at(days, hour, minute), price_per_seat=price, total_seats=seats,
            )

        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"  Drivers: {', '.join(DRIVERS)}   Passengers: {', '.join(PASSENGERS)}   Password: {DEMO_PASSWORD}")
        self.stdout.write(f"  Admin: {ADMIN_USERNAME} / {ADMIN_PASSWORD}")
