from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.forms import TripFilterForm, TripForm
from rides.forms.trip_form import DATETIME_LOCAL
from rides.models import Trip
from tests.helpers import make_booking, make_trip, make_user

def trip_data(**overrides):
    when = timezone.localtime(timezone.now() + timedelta(days=3))
    data = {
        "from_city": "Bishkek",
        "to_city": "Osh",
        "departure": when.strftime(DATETIME_LOCAL),
        "price_per_seat": "800",
        "total_seats": "3",
    }
    data.update(overrides)
    return data

class TripFormTests(TestCase):
    def test_valid_data_is_accepted(self):
        form = TripForm(trip_data())
        self.assertTrue(form.is_valid(), form.errors)

    def test_valid_form_saves_a_trip_for_the_driver(self):
        driver = make_user()
        form = TripForm(trip_data(from_city="  Bishkek "))
        trip = form.save(commit=False)
        trip.driver = driver
        trip.save()
        self.assertEqual(Trip.objects.get().from_city, "Bishkek")  # spaces removed
        self.assertEqual(Trip.objects.get().driver, driver)

    def test_driver_is_not_a_form_field(self):
        self.assertNotIn("driver", TripForm().fields)

    def test_past_departure_is_rejected(self):
        past = timezone.localtime(timezone.now() - timedelta(hours=1)).strftime(DATETIME_LOCAL)
        form = TripForm(trip_data(departure=past))
        self.assertFalse(form.is_valid())
        self.assertIn("departure", form.errors)

    def test_same_city_is_rejected_ignoring_case(self):
        form = TripForm(trip_data(from_city="Osh", to_city=" osh "))
        self.assertFalse(form.is_valid())
        self.assertIn("to_city", form.errors)

    def test_blank_city_is_rejected(self):
        form = TripForm(trip_data(from_city=""))
        self.assertFalse(form.is_valid())
        self.assertIn("from_city", form.errors)

    def test_bad_numbers_are_rejected_not_crashing(self):
        for field, value in [
            ("total_seats", "0"), ("total_seats", "9"), ("total_seats", "abc"), ("total_seats", "-1"),
            ("price_per_seat", "0"), ("price_per_seat", "-5"), ("price_per_seat", "abc"),
            ("price_per_seat", "99999999999"),
        ]:
            with self.subTest(field=field, value=value):
                form = TripForm(trip_data(**{field: value}))
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_bad_date_is_rejected_not_crashing(self):
        form = TripForm(trip_data(departure="not a date"))
        self.assertFalse(form.is_valid())
        self.assertIn("departure", form.errors)

    def test_edit_cannot_reduce_seats_below_booked_seats(self):
        trip = make_trip(total_seats=4)
        make_booking(trip, make_user("p1", role=User.Role.PASSENGER), seats=3)
        data = trip_data(
            from_city=trip.from_city, to_city=trip.to_city,
            departure=timezone.localtime(trip.departure).strftime(DATETIME_LOCAL),
            price_per_seat=str(trip.price_per_seat), total_seats="2",
        )
        form = TripForm(data, instance=trip)
        self.assertFalse(form.is_valid())
        self.assertIn("total_seats", form.errors)

    def test_edit_can_set_seats_equal_to_booked_seats(self):
        trip = make_trip(total_seats=4)
        make_booking(trip, make_user("p1", role=User.Role.PASSENGER), seats=3)
        data = trip_data(
            from_city=trip.from_city, to_city=trip.to_city,
            departure=timezone.localtime(trip.departure).strftime(DATETIME_LOCAL),
            price_per_seat=str(trip.price_per_seat), total_seats="3",
        )
        self.assertTrue(TripForm(data, instance=trip).is_valid())

    def test_edit_keeps_unchanged_departure_even_if_it_is_now_past(self):
        trip = make_trip(departure=timezone.now() - timedelta(days=1))
        data = trip_data(
            from_city=trip.from_city, to_city=trip.to_city,
            departure=timezone.localtime(trip.departure).strftime(DATETIME_LOCAL),
            price_per_seat="600", total_seats=str(trip.total_seats),
        )
        self.assertTrue(TripForm(data, instance=trip).is_valid())
