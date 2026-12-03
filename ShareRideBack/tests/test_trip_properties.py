from django.core.exceptions import FieldDoesNotExist
from django.test import TestCase

from accounts.models import User
from rides.models import Booking, Trip

from .helpers import make_booking, make_trip, make_user


class TripSeatTests(TestCase):
    def setUp(self):
        self.trip = make_trip(total_seats=4)
        self.anna = make_user("anna", role=User.Role.PASSENGER)
        self.bek = make_user("bek", role=User.Role.PASSENGER)

    def test_trip_without_bookings_has_every_seat_free(self):
        self.assertEqual((self.trip.booked_seats, self.trip.free_seats), (0, 4))
        self.assertFalse(self.trip.is_full)

    def test_confirmed_bookings_are_added_up(self):
        make_booking(self.trip, self.anna, seats=2)
        make_booking(self.trip, self.bek, seats=1)
        self.assertEqual((self.trip.booked_seats, self.trip.free_seats), (3, 1))
        self.assertFalse(self.trip.is_full)

    def test_cancelled_bookings_give_their_seats_back(self):
        make_booking(self.trip, self.anna, seats=3, status=Booking.Status.CANCELLED)
        make_booking(self.trip, self.bek, seats=1)
        self.assertEqual((self.trip.booked_seats, self.trip.free_seats), (1, 3))

    def test_other_trips_do_not_count(self):
        other = make_trip(from_city="Osh", to_city="Naryn", total_seats=4)
        make_booking(other, self.anna, seats=4)
        self.assertEqual(self.trip.free_seats, 4)

    def test_trip_is_full_when_all_seats_are_booked(self):
        make_booking(self.trip, self.anna, seats=3)
        make_booking(self.trip, self.bek, seats=1)
        self.assertEqual(self.trip.free_seats, 0)
        self.assertTrue(self.trip.is_full)

    def test_free_seats_follow_a_cancellation_immediately(self):
        booking = make_booking(self.trip, self.anna, seats=4)
        self.assertTrue(self.trip.is_full)
        booking.status = Booking.Status.CANCELLED
        booking.save()
        self.assertEqual(self.trip.free_seats, 4)  # nothing to refresh: it is calculated, not stored
        self.assertFalse(self.trip.is_full)

    def test_seat_numbers_are_not_database_columns(self):
        for name in ("booked_seats", "free_seats", "is_full"):
            with self.subTest(name=name), self.assertRaises(FieldDoesNotExist):
                Trip._meta.get_field(name)
