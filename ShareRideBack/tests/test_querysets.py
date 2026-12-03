from datetime import timedelta

from django.db.models import QuerySet
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.models import Review, Trip
from rides.querysets import TRIP_SORTING

from .helpers import make_booking, make_trip, make_user


def noon(days_from_today):
    """Local noon N days from today (noon keeps date tests away from midnight edge cases)."""
    return (timezone.localtime() + timedelta(days=days_from_today)).replace(hour=12, minute=0, second=0, microsecond=0)


def rate(driver, stars, passenger_name):
    """Give `driver` one review of `stars` stars, through a booking on one of their past trips."""
    passenger = make_user(passenger_name, role=User.Role.PASSENGER)
    past = make_trip(driver, departure=timezone.now() - timedelta(days=1))
    return Review.objects.create(booking=make_booking(past, passenger), rating=stars)


class WithRatingTests(TestCase):
    def test_rating_is_the_average_and_review_count_is_counted(self):
        driver = make_user()
        rate(driver, 5, "a1")
        rate(driver, 3, "a2")
        trip = Trip.objects.with_rating().get(pk=make_trip(driver).pk)
        self.assertEqual(trip.driver_rating, 4.0)
        self.assertEqual(trip.driver_review_count, 2)

    def test_driver_without_reviews_has_no_rating(self):
        trip = Trip.objects.with_rating().get(pk=make_trip().pk)
        self.assertIsNone(trip.driver_rating)
        self.assertEqual(trip.driver_review_count, 0)

    def test_reviews_of_all_the_drivers_trips_count_but_other_drivers_do_not(self):
        driver, other = make_user("d1"), make_user("d2")
        rate(driver, 5, "a1")
        rate(other, 1, "a2")
        mine = Trip.objects.with_rating().get(pk=make_trip(driver).pk)
        theirs = Trip.objects.with_rating().get(pk=make_trip(other).pk)
        self.assertEqual((mine.driver_rating, theirs.driver_rating), (5.0, 1.0))

    def test_calling_it_twice_is_safe(self):
        driver = make_user()
        rate(driver, 4, "a1")
        make_trip(driver)
        trips = Trip.objects.with_rating().with_rating()
        self.assertEqual(trips.get(departure__gt=timezone.now()).driver_rating, 4.0)

    def test_the_count_is_not_inflated_when_the_driver_has_many_trips(self):
        driver = make_user()
        rate(driver, 5, "a1")
        for _ in range(3):
            make_trip(driver)
        counts = {t.driver_review_count for t in Trip.objects.with_rating().filter(departure__gt=timezone.now())}
        self.assertEqual(counts, {1})


class SearchTests(TestCase):
    def setUp(self):
        driver = make_user()
        self.karakol = make_trip(driver, from_city="Bishkek", to_city="Karakol", departure=noon(1))
        self.naryn = make_trip(driver, from_city="Bishkek", to_city="Naryn", departure=noon(3))
        self.jalal = make_trip(driver, from_city="Osh", to_city="Jalal-Abad", departure=noon(1) + timedelta(hours=2))
        self.tokmok = make_trip(driver, from_city="Бишкек", to_city="Токмок", departure=noon(2))

    def found(self, **kwargs):
        return set(Trip.objects.search(**kwargs))

    def test_no_arguments_returns_everything(self):
        self.assertEqual(len(self.found()), 4)

    def test_from_city_ignores_case_and_matches_part_of_the_name(self):
        self.assertEqual(self.found(from_city="bISH"), {self.karakol, self.naryn})

    def test_to_city_ignores_case(self):
        self.assertEqual(self.found(to_city="KARAKOL"), {self.karakol})

    def test_date_matches_the_day_of_departure(self):
        day = noon(1).date()
        self.assertEqual(self.found(date=day), {self.karakol, self.jalal})

    def test_filters_combine(self):
        self.assertEqual(self.found(from_city="Bishkek", to_city="Naryn"), {self.naryn})
        self.assertEqual(self.found(from_city="Bishkek", date=noon(1).date()), {self.karakol})

    def test_empty_blank_and_none_values_are_ignored(self):
        self.assertEqual(len(self.found(from_city="", to_city="   ", date=None)), 4)
        self.assertEqual(len(self.found(from_city=None, to_city=None)), 4)

    def test_surrounding_spaces_are_trimmed(self):
        self.assertEqual(self.found(to_city="  Naryn "), {self.naryn})

    def test_cyrillic_search_ignores_case_too(self):
        for text in ("бишкек", "БИШКЕК", "Бишкек", "ишк"):
            with self.subTest(text=text):
                self.assertEqual(self.found(from_city=text), {self.tokmok})

    def test_cyrillic_and_latin_filters_combine(self):
        self.assertEqual(self.found(from_city="бишкек", to_city="ТОКМ"), {self.tokmok})
        self.assertEqual(self.found(from_city="бишкек", to_city="Naryn"), set())

    def test_no_match_gives_an_empty_result(self):
        self.assertEqual(self.found(from_city="Atlantis"), set())
        self.assertEqual(self.found(from_city="Атлантида"), set())

    def test_the_result_is_still_a_queryset_that_can_be_chained(self):
        result = Trip.objects.search(from_city="bishkek")
        self.assertIsInstance(result, QuerySet)
        self.assertEqual(result.filter(to_city="Naryn").count(), 1)
        self.assertEqual(Trip.objects.filter(to_city="Naryn").search(from_city="Bishkek").count(), 1)


class SortedByTests(TestCase):
    def setUp(self):
        self.star, self.average, self.newbie = make_user("star"), make_user("average"), make_user("newbie")
        rate(self.star, 5, "r1")
        rate(self.average, 3, "r2")
        self.mid = make_trip(self.average, from_city="Bishkek", to_city="Talas", price_per_seat=400, departure=noon(2))
        self.cheap = make_trip(self.newbie, from_city="Bishkek", to_city="Naryn", price_per_seat=200, departure=noon(3))
        self.top = make_trip(self.star, from_city="Bishkek", to_city="Karakol", price_per_seat=800, departure=noon(1))

    def upcoming(self, key):
        return list(Trip.objects.filter(departure__gt=timezone.now()).sorted_by(key))

    def test_earliest_first(self):
        self.assertEqual(self.upcoming("earliest"), [self.top, self.mid, self.cheap])

    def test_empty_none_and_unknown_keys_fall_back_to_earliest(self):
        for key in (None, "", "no-such-key"):
            with self.subTest(key=key):
                self.assertEqual(self.upcoming(key), [self.top, self.mid, self.cheap])

    def test_cheapest_first(self):
        self.assertEqual(self.upcoming("cheapest"), [self.cheap, self.mid, self.top])

    def test_best_rated_first_and_unrated_drivers_last(self):
        self.assertEqual(self.upcoming("best_rated"), [self.top, self.mid, self.cheap])

    def test_equal_price_is_ordered_by_departure(self):
        same_price = make_trip(self.newbie, to_city="Osh", price_per_seat=200, departure=noon(1))
        self.assertEqual(self.upcoming("cheapest")[:2], [same_price, self.cheap])

    def test_sorting_also_adds_the_rating(self):
        first = self.upcoming("best_rated")[0]
        self.assertEqual((first.driver_rating, first.driver_review_count), (5.0, 1))

    def test_it_works_after_with_rating_and_after_search(self):
        rated_first = Trip.objects.with_rating().sorted_by("best_rated").filter(departure__gt=timezone.now())
        self.assertEqual(list(rated_first), [self.top, self.mid, self.cheap])
        searched = Trip.objects.search(to_city="a").filter(departure__gt=timezone.now()).sorted_by("cheapest")
        self.assertEqual(list(searched), [self.cheap, self.mid, self.top])  # Naryn, Talas, Karakol all contain "a"

    def test_the_sort_options_are_the_agreed_contract(self):
        self.assertEqual(list(TRIP_SORTING), ["earliest", "cheapest", "best_rated"])
        self.assertTrue(all(isinstance(label, str) and label for label, _ordering in TRIP_SORTING.values()))
