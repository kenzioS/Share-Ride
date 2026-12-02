from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.models import Trip

from rides.management.commands.seed_demo import DEMO_PASSWORD, DRIVERS, PASSENGERS, UPCOMING_TRIPS


def seed(*args):
    out = StringIO()
    call_command("seed_demo", *args, stdout=out)
    return out.getvalue()


class SeedDemoTests(TestCase):
    def test_it_creates_drivers_passengers_admin_and_trips(self):
        seed()
        self.assertEqual(User.objects.filter(role=User.Role.DRIVER).count(), len(DRIVERS))
        self.assertEqual(User.objects.filter(role=User.Role.PASSENGER, is_superuser=False).count(), len(PASSENGERS))
        self.assertTrue(User.objects.get(username="admin").is_superuser)
        self.assertEqual(Trip.objects.count(), len(UPCOMING_TRIPS))

    def test_demo_users_can_log_in_with_the_documented_password(self):
        seed()
        for name in (*DRIVERS, *PASSENGERS):
            self.assertTrue(User.objects.get(username=name).check_password(DEMO_PASSWORD), name)
        self.assertTrue(User.objects.get(username="admin").check_password("admin12345"))

    def test_seeded_trips_are_valid_upcoming_and_belong_to_demo_drivers(self):
        seed()
        for trip in Trip.objects.all():
            trip.full_clean()  # validators, choices and clean() all pass
            self.assertGreater(trip.departure, timezone.now())
            self.assertIn(trip.driver.username, DRIVERS)
            self.assertTrue(trip.driver.is_driver)

    def test_running_it_twice_does_not_duplicate_anything(self):
        seed()
        message = seed()
        self.assertIn("already exists", message)
        self.assertEqual(User.objects.count(), len(DRIVERS) + len(PASSENGERS) + 1)
        self.assertEqual(Trip.objects.count(), len(UPCOMING_TRIPS))

    def test_reset_rebuilds_the_demo_data_and_keeps_one_admin(self):
        seed()
        Trip.objects.first().delete()
        User.objects.get(username="aibek").delete()
        seed("--reset")
        self.assertEqual(Trip.objects.count(), len(UPCOMING_TRIPS))
        self.assertTrue(User.objects.filter(username="aibek").exists())
        self.assertEqual(User.objects.filter(username="admin").count(), 1)
