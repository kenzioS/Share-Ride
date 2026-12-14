from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.models import Booking, Trip
from rides.services import BookingService

from .helpers import make_booking, make_trip, make_user


class BookingServiceTests(TestCase):
    def setUp(self):
        self.driver = make_user("driver", role=User.Role.DRIVER)
        self.passenger = make_user("pax", role=User.Role.PASSENGER)
        self.trip = make_trip(self.driver, total_seats=4, price_per_seat=Decimal("500.00"))

    def test_booking_reserves_seats_with_the_price_locked_in(self):
        booking = BookingService.book(trip=self.trip, passenger=self.passenger, seats=2)

        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        self.assertEqual(booking.seats, 2)
        self.assertEqual(booking.total_price, Decimal("1000.00"))
        self.assertEqual(booking.pricing_plan, "Standard price")
        self.assertEqual(self.trip.free_seats, 2)

    def test_booking_three_seats_applies_the_ten_percent_group_discount(self):
        trip = make_trip(self.driver, total_seats=3, price_per_seat=Decimal("500.00"))

        booking = BookingService.book(trip=trip, passenger=self.passenger, seats=3)

        self.assertEqual(booking.seats, 3)
        self.assertEqual(booking.total_price, Decimal("1350.00"))  # 1500 - 10%
        self.assertEqual(booking.pricing_plan, "Group discount")

    def test_four_seats_also_get_the_group_discount(self):
        booking = BookingService.book(trip=self.trip, passenger=self.passenger, seats=4)

        self.assertEqual(booking.total_price, Decimal("1800.00"))  # 2000 - 10%
        self.assertEqual(booking.pricing_plan, "Group discount")

    def test_driver_cannot_book_a_seat_on_their_own_trip(self):
        with self.assertRaisesMessage(ValidationError, "own trip"):
            BookingService.book(trip=self.trip, passenger=self.driver, seats=1)

    def test_cancelled_trip_cannot_be_booked(self):
        self.trip.status = Trip.Status.CANCELLED
        self.trip.save()

        with self.assertRaisesMessage(ValidationError, "cancelled"):
            BookingService.book(trip=self.trip, passenger=self.passenger, seats=1)

    def test_past_trip_cannot_be_booked(self):
        self.trip.departure = timezone.now() - timedelta(hours=1)
        self.trip.save()

        with self.assertRaisesMessage(ValidationError, "already departed"):
            BookingService.book(trip=self.trip, passenger=self.passenger, seats=1)

    def test_cannot_book_more_seats_than_are_free(self):
        make_booking(self.trip, make_user("other", role=User.Role.PASSENGER), seats=3)

        with self.assertRaises(ValidationError) as caught:
            BookingService.book(trip=self.trip, passenger=self.passenger, seats=2)

        self.assertIn("seats", caught.exception.message_dict)
        self.assertEqual(self.trip.free_seats, 1)

    def test_cannot_have_two_confirmed_bookings_on_the_same_trip(self):
        BookingService.book(trip=self.trip, passenger=self.passenger, seats=1)

        with self.assertRaisesMessage(ValidationError, "already have a booking"):
            BookingService.book(trip=self.trip, passenger=self.passenger, seats=1)

    def test_passenger_can_rebook_after_cancelling(self):
        first = BookingService.book(trip=self.trip, passenger=self.passenger, seats=1)
        BookingService.cancel(booking=first, passenger=self.passenger)

        second = BookingService.book(trip=self.trip, passenger=self.passenger, seats=1)
        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(self.trip.free_seats, 3)

    def test_seats_must_be_a_positive_whole_number(self):
        for seats in (0, -1, "two", None):
            with self.subTest(seats=seats), self.assertRaises(ValidationError):
                BookingService.book(trip=self.trip, passenger=self.passenger, seats=seats)

    def test_cancelling_frees_the_seats(self):
        booking = BookingService.book(trip=self.trip, passenger=self.passenger, seats=3)

        BookingService.cancel(booking=booking, passenger=self.passenger)

        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.assertEqual(self.trip.free_seats, 4)

    def test_cancelling_twice_is_rejected(self):
        booking = BookingService.book(trip=self.trip, passenger=self.passenger, seats=1)
        BookingService.cancel(booking=booking, passenger=self.passenger)

        with self.assertRaisesMessage(ValidationError, "already cancelled"):
            BookingService.cancel(booking=booking, passenger=self.passenger)

    def test_cannot_cancel_after_departure(self):
        booking = BookingService.book(trip=self.trip, passenger=self.passenger, seats=1)
        self.trip.departure = timezone.now() - timedelta(minutes=1)
        self.trip.save()

        with self.assertRaisesMessage(ValidationError, "already departed"):
            BookingService.cancel(booking=booking, passenger=self.passenger)

    def test_cannot_cancel_someone_elses_booking(self):
        other = make_user("other", role=User.Role.PASSENGER)
        booking = make_booking(self.trip, other)

        with self.assertRaisesMessage(ValidationError, "own booking"):
            BookingService.cancel(booking=booking, passenger=self.passenger)
