from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.management.commands.seed_demo import DEMO_PASSWORD, DRIVERS, PASSENGERS, PAST_TRIPS, UPCOMING_BOOKINGS, UPCOMING_TRIPS
from rides.models import Booking, Review, Trip

TRIPS = len(UPCOMING_TRIPS) + len(PAST_TRIPS)
BOOKINGS = len(UPCOMING_BOOKINGS) + sum(len(p[-1]) for p in PAST_TRIPS)
REVIEWS = sum(len(p[-1]) for p in PAST_TRIPS)


def seed(*args):
    out = StringIO()
    call_command("seed_demo", *args, stdout=out)
    return out.getvalue()


class SeedDemoTests(TestCase):
    def test_it_creates_users_trips_bookings_and_reviews(self):
        seed()
        self.assertEqual(User.objects.filter(role=User.Role.DRIVER).count(), len(DRIVERS))
        self.assertEqual(User.objects.filter(role=User.Role.PASSENGER, is_superuser=False).count(), len(PASSENGERS))
        self.assertTrue(User.objects.get(username="admin").is_superuser)
        self.assertEqual((Trip.objects.count(), Booking.objects.count(), Review.objects.count()), (TRIPS, BOOKINGS, REVIEWS))

    def test_demo_users_can_log_in_with_the_documented_password(self):
        seed()
        for name in (*DRIVERS, *PASSENGERS):
            self.assertTrue(User.objects.get(username=name).check_password(DEMO_PASSWORD), name)
        self.assertTrue(User.objects.get(username="admin").check_password("admin12345"))

    def test_every_seeded_trip_is_valid_and_belongs_to_a_demo_driver(self):
        seed()
        for trip in Trip.objects.all():
            trip.full_clean()
            self.assertIn(trip.driver.username, DRIVERS)

    def test_five_trips_are_upcoming_and_two_are_in_the_past(self):
        seed()
        self.assertEqual(Trip.objects.filter(departure__gt=timezone.now()).count(), len(UPCOMING_TRIPS))
        self.assertEqual(Trip.objects.filter(departure__lt=timezone.now()).count(), len(PAST_TRIPS))

    def test_exactly_one_upcoming_trip_is_full(self):
        seed()
        full = [t for t in Trip.objects.filter(departure__gt=timezone.now()) if t.is_full]
        self.assertEqual([(t.from_city, t.to_city) for t in full], [("Osh", "Jalal-Abad")])
        self.assertEqual(full[0].free_seats, 0)

    def test_the_cancelled_booking_gives_its_seat_back(self):
        seed()
        karakol = Trip.objects.get(to_city="Karakol")
        self.assertEqual(karakol.bookings.filter(status="cancelled").count(), 1)
        self.assertEqual(karakol.free_seats, karakol.total_seats)

    def test_the_three_seat_booking_got_the_group_discount(self):
        seed()
        booking = Booking.objects.get(trip__to_city="Talas")
        self.assertEqual((booking.seats, booking.pricing_plan, booking.total_price), (3, "Group discount", Decimal("1620.00")))

    def test_driver_ratings_are_visible(self):
        seed()
        ratings = {}
        for trip in Trip.objects.with_rating():
            ratings[trip.driver.username] = (round(trip.driver_rating, 1), trip.driver_review_count)
        self.assertEqual(ratings, {"aibek": (4.7, 3), "nurlan": (3.5, 2)})

    def test_the_data_is_consistent(self):
        seed()
        for trip in Trip.objects.all():
            self.assertLessEqual(trip.booked_seats, trip.total_seats, f"{trip} is overbooked")
        for review in Review.objects.select_related("booking__trip"):
            self.assertTrue(review.booking.trip.is_past)
            self.assertEqual(review.booking.status, Booking.Status.CONFIRMED)

    def test_running_it_twice_does_not_duplicate_anything(self):
        seed()
        self.assertIn("already exists", seed())
        self.assertEqual((Trip.objects.count(), Booking.objects.count(), Review.objects.count()), (TRIPS, BOOKINGS, REVIEWS))

    def test_reset_rebuilds_everything_and_keeps_one_admin(self):
        seed()
        Trip.objects.first().delete()
        Review.objects.first().delete()
        User.objects.get(username="aibek").delete()
        seed("--reset")
        self.assertEqual((Trip.objects.count(), Booking.objects.count(), Review.objects.count()), (TRIPS, BOOKINGS, REVIEWS))
        self.assertEqual(User.objects.filter(username="admin").count(), 1)
