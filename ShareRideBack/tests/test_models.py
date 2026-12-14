"""The data model itself: fields, relations, validation, and the rules the DATABASE enforces."""
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.models import Booking, Review, Trip

from .helpers import make_booking, make_trip, make_user


def refused(action):
    """True if the database refused the action (raised IntegrityError)."""
    try:
        with transaction.atomic():
            action()
    except IntegrityError:
        return True
    return False


class UserModelTests(TestCase):
    def test_role_defaults_to_passenger_and_helpers_follow_the_role(self):
        passenger = User.objects.create_user("p", password="x")
        driver = User.objects.create_user("d", password="x", role=User.Role.DRIVER)
        self.assertEqual(passenger.role, User.Role.PASSENGER)
        self.assertTrue(passenger.is_passenger and not passenger.is_driver)
        self.assertTrue(driver.is_driver and not driver.is_passenger)

    def test_phone_is_optional_and_name_is_readable(self):
        user = User.objects.create_user("aibek", password="x")
        self.assertEqual((user.phone, str(user)), ("", "aibek"))
        user.first_name, user.last_name = "Aibek", "Uulu"
        self.assertEqual(str(user), "Aibek Uulu")

    def test_password_is_stored_hashed(self):
        user = make_user("hashed")
        self.assertNotEqual(user.password, "pass12345")
        self.assertTrue(user.check_password("pass12345"))


class TripModelTests(TestCase):
    def test_a_valid_trip_is_stored_and_retrieved_with_all_its_values(self):
        driver = make_user()
        departure = timezone.now() + timedelta(days=3)
        trip = make_trip(driver, from_city="Bishkek", to_city="Karakol", departure=departure,
                         price_per_seat=Decimal("900.50"), total_seats=3)
        saved = Trip.objects.get(pk=trip.pk)
        self.assertEqual((saved.from_city, saved.to_city, saved.total_seats), ("Bishkek", "Karakol", 3))
        self.assertEqual((saved.price_per_seat, saved.status, saved.driver), (Decimal("900.50"), "open", driver))
        self.assertEqual(saved.departure, departure)

    def test_route_and_text_form(self):
        trip = make_trip(from_city="Osh", to_city="Naryn")
        self.assertEqual(trip.route, "Osh → Naryn")
        self.assertIn("Osh → Naryn", str(trip))

    def test_is_past_and_is_cancelled(self):
        self.assertFalse(make_trip().is_past)
        self.assertTrue(make_trip(departure=timezone.now() - timedelta(minutes=1)).is_past)
        self.assertTrue(make_trip(status=Trip.Status.CANCELLED).is_cancelled)
        self.assertFalse(make_trip().is_cancelled)

    def test_same_departure_and_destination_is_invalid_whatever_the_case_or_spaces(self):
        with self.assertRaises(ValidationError) as caught:
            make_trip(from_city="Osh", to_city="  oSH ").full_clean()
        self.assertIn("to_city", caught.exception.message_dict)

    def test_validators_reject_nonsense_values(self):
        driver = make_user()
        for field, value in [("total_seats", 0), ("total_seats", 9), ("price_per_seat", Decimal("0"))]:
            values = {"driver": driver, "from_city": "A", "to_city": "B", "car_brand": "Toyota Camry",
                      "departure": timezone.now() + timedelta(days=1),
                      "price_per_seat": Decimal("500"), "total_seats": 4, field: value}
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValidationError) as caught:
                    Trip(**values).full_clean()  # not saved: we only ask Django to validate it
                self.assertIn(field, caught.exception.message_dict)

    def test_the_database_itself_refuses_zero_seats_and_zero_price(self):
        self.assertTrue(refused(lambda: make_trip(total_seats=0)))
        self.assertTrue(refused(lambda: make_trip(price_per_seat=Decimal("0"))))

    def test_trips_are_ordered_by_departure(self):
        later = make_trip(departure=timezone.now() + timedelta(days=5))
        sooner = make_trip(departure=timezone.now() + timedelta(days=1))
        self.assertEqual(list(Trip.objects.all()), [sooner, later])


class BookingModelTests(TestCase):
    def setUp(self):
        self.trip = make_trip(total_seats=4)
        self.anna = make_user("anna", role=User.Role.PASSENGER)
        self.bek = make_user("bek", role=User.Role.PASSENGER)

    def test_defaults(self):
        booking = make_booking(self.trip, self.anna, seats=2)
        self.assertEqual((booking.status, booking.pricing_plan), ("confirmed", "Standard price"))
        self.assertEqual(booking.total_price, self.trip.price_per_seat * 2)

    def test_the_database_refuses_zero_seats(self):
        self.assertTrue(refused(lambda: make_booking(self.trip, self.anna, seats=0)))

    def test_a_passenger_cannot_have_two_confirmed_bookings_on_one_trip(self):
        make_booking(self.trip, self.anna)
        self.assertTrue(refused(lambda: make_booking(self.trip, self.anna)))

    def test_after_cancelling_the_same_passenger_can_book_again(self):
        first = make_booking(self.trip, self.anna)
        first.status = Booking.Status.CANCELLED
        first.save()
        make_booking(self.trip, self.anna)  # no error
        self.assertEqual(Booking.objects.filter(passenger=self.anna, trip=self.trip).count(), 2)

    def test_different_passengers_and_different_trips_are_allowed(self):
        other_trip = make_trip(from_city="Osh", to_city="Naryn")
        make_booking(self.trip, self.anna)
        make_booking(self.trip, self.bek)
        make_booking(other_trip, self.anna)
        self.assertEqual(Booking.objects.count(), 3)

    def test_can_be_reviewed_follows_status_departure_and_existing_review(self):
        past = make_trip(departure=timezone.now() - timedelta(days=1))
        done = make_booking(past, self.anna)
        self.assertTrue(done.is_active and done.can_be_reviewed and not done.has_review)
        self.assertFalse(make_booking(self.trip, self.anna).can_be_reviewed)  # trip has not departed
        self.assertFalse(make_booking(past, self.bek, status=Booking.Status.CANCELLED).can_be_reviewed)
        Review.objects.create(booking=done, rating=5)
        done = Booking.objects.get(pk=done.pk)
        self.assertTrue(done.has_review)
        self.assertFalse(done.can_be_reviewed)


class ReviewModelTests(TestCase):
    def setUp(self):
        self.driver = make_user()
        self.anna = make_user("anna", role=User.Role.PASSENGER)
        self.trip = make_trip(self.driver, departure=timezone.now() - timedelta(days=1))
        self.booking = make_booking(self.trip, self.anna)

    def test_a_review_is_stored_and_reachable_from_its_booking(self):
        review = Review.objects.create(booking=self.booking, rating=4, comment="Smooth")
        self.assertEqual(Booking.objects.get(pk=self.booking.pk).review, review)
        self.assertEqual((review.passenger, review.driver), (self.anna, self.driver))

    def test_the_database_refuses_ratings_outside_1_to_5(self):
        for rating in (0, 6, 9):
            with self.subTest(rating=rating):
                self.assertTrue(refused(lambda: Review.objects.create(booking=self.booking, rating=rating)))

    def test_all_ratings_from_1_to_5_are_accepted(self):
        for rating in range(1, 6):
            booking = make_booking(make_trip(self.driver, departure=timezone.now() - timedelta(days=2)), self.anna)
            Review.objects.create(booking=booking, rating=rating)
        self.assertEqual(Review.objects.count(), 5)

    def test_one_booking_can_have_only_one_review(self):
        Review.objects.create(booking=self.booking, rating=5)
        self.assertTrue(refused(lambda: Review.objects.create(booking=self.booking, rating=1)))

    def test_deleting_a_trip_removes_its_bookings_and_reviews(self):
        Review.objects.create(booking=self.booking, rating=5)
        self.trip.delete()
        self.assertEqual((Booking.objects.count(), Review.objects.count()), (0, 0))


class RelationsAndInheritanceTests(TestCase):
    def test_related_names_the_rest_of_the_team_relies_on(self):
        driver = make_user()
        anna = make_user("anna", role=User.Role.PASSENGER)
        trip = make_trip(driver)
        booking = make_booking(trip, anna)
        self.assertEqual(list(driver.trips.all()), [trip])
        self.assertEqual(list(trip.bookings.all()), [booking])
        self.assertEqual(list(anna.bookings.all()), [booking])

    def test_trip_booking_and_review_all_get_timestamps_from_the_abstract_base(self):
        trip = make_trip()
        booking = make_booking(trip, make_user("anna", role=User.Role.PASSENGER))
        review = Review.objects.create(booking=booking, rating=5)
        for obj in (trip, booking, review):
            self.assertIsNotNone(obj.created_at)
            self.assertIsNotNone(obj.updated_at)

    def test_updated_at_moves_forward_when_a_row_is_saved(self):
        trip = make_trip()
        before = trip.updated_at
        trip.price_per_seat = Decimal("999")
        trip.save()
        trip.refresh_from_db()
        self.assertGreater(trip.updated_at, before)

    def test_the_abstract_base_class_has_no_table_of_its_own(self):
        tables = set(connection.introspection.table_names())
        self.assertNotIn("rides_timestampedmodel", tables)
        self.assertTrue({"accounts_user", "rides_trip", "rides_booking", "rides_review"} <= tables)
