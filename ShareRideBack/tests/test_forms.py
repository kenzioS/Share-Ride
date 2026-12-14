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
        "car_brand": "Toyota Camry",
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

    def test_car_brand_is_required_and_spaces_are_removed(self):
        self.assertFalse(TripForm(trip_data(car_brand="   ")).is_valid())
        form = TripForm(trip_data(car_brand="  Toyota Camry "))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["car_brand"], "Toyota Camry")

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
       

class TripFilterFormTests(TestCase):
    def setUp(self):
        self.driver = make_user()
        self.cheap = make_trip(self.driver, from_city="Bishkek", to_city="Osh",
                               price_per_seat=Decimal("300"), departure=timezone.now() + timedelta(days=5))
        self.dear = make_trip(self.driver, from_city="Bishkek", to_city="Karakol",
                              price_per_seat=Decimal("900"), departure=timezone.now() + timedelta(days=2))
        self.other = make_trip(self.driver, from_city="Naryn", to_city="Osh",
                               price_per_seat=Decimal("500"), departure=timezone.now() + timedelta(days=3))

    def search(self, **params):
        return list(TripFilterForm(params).apply(Trip.objects.all()))

    def test_empty_search_returns_everything_earliest_first(self):
        self.assertEqual(self.search(), [self.dear, self.other, self.cheap])

    def test_filter_by_from_city_ignores_case(self):
        self.assertEqual(set(self.search(from_city="bISH")), {self.cheap, self.dear})

    def test_filter_by_to_city(self):
        self.assertEqual(set(self.search(to_city="osh")), {self.cheap, self.other})

    def test_filter_by_both_cities(self):
        self.assertEqual(self.search(from_city="bishkek", to_city="osh"), [self.cheap])

    def test_filter_by_date(self):
        day = timezone.localtime(self.other.departure).date().isoformat()
        self.assertEqual(self.search(date=day), [self.other])

    def test_sort_cheapest(self):
        self.assertEqual(self.search(sort="cheapest"), [self.cheap, self.other, self.dear])

    def test_no_match_returns_empty_list(self):
        self.assertEqual(self.search(from_city="Atlantis"), [])

    def test_bad_date_is_ignored_and_reported(self):
        form = TripFilterForm({"date": "32/13/abc", "from_city": "naryn"})
        result = list(form.apply(Trip.objects.all()))
        self.assertEqual(result, [self.other])  # the valid field still works
        self.assertIn("date", form.errors)

    def test_unknown_sort_is_reported_and_falls_back_to_earliest(self):
        form = TripFilterForm({"sort": "hack"})
        result = list(form.apply(Trip.objects.all()))
        self.assertIn("sort", form.errors)
        self.assertEqual(result, [self.dear, self.other, self.cheap])

    def test_sort_choices_come_from_trip_sorting(self):
        keys = [key for key, _label in TripFilterForm().fields["sort"].choices]
        self.assertEqual(keys, ["earliest", "cheapest", "best_rated"])

    def test_cyrillic_search_ignores_case(self):
        make_trip(self.driver, from_city="Бишкек", to_city="Ош")
        self.assertEqual(len(self.search(from_city="бишкек")), 1)
