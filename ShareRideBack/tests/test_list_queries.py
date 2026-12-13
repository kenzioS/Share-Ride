"""List pages must not ask the database one extra question per trip (the "N+1 problem")."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.models import Booking, Review, Trip

from .helpers import make_booking, make_trip, make_user


def rate(driver, stars, passenger_name):
    passenger = make_user(passenger_name, role=User.Role.PASSENGER)
    past = make_trip(driver, departure=timezone.now() - timedelta(days=1))
    Review.objects.create(booking=make_booking(past, passenger), rating=stars)


def read_everything_a_card_shows(trips):
    return [(t.route, t.driver.username, t.free_seats, t.is_full, t.driver_rating, t.driver_review_count) for t in trips]


class TripListQueryTests(TestCase):
    def setUp(self):
        self.driver = make_user()
        rate(self.driver, 5, "r1")
        rate(self.driver, 3, "r2")
        self.anna = make_user("anna", role=User.Role.PASSENGER)
        self.trips = [make_trip(self.driver, to_city=f"City{i}", total_seats=4) for i in range(6)]
        make_booking(self.trips[0], self.anna, seats=2)
        make_booking(self.trips[1], self.anna, seats=4)  # full
        make_booking(self.trips[2], self.anna, seats=3, status=Booking.Status.CANCELLED)

    def upcoming(self):
        return Trip.objects.filter(departure__gt=timezone.now())

    def test_for_list_loads_a_whole_page_of_cards_in_one_query(self):
        with self.assertNumQueries(1):
            read_everything_a_card_shows(self.upcoming().for_list())

    def test_without_for_list_the_same_page_needs_many_queries(self):
        trips = list(self.upcoming().with_rating())  # no select_related, no seat annotation
        with self.assertNumQueries(len(trips) * 2):  # per trip: one for the driver, one for the seats
            [(t.driver.username, t.free_seats) for t in trips]

    def test_the_numbers_are_the_same_with_and_without_the_shortcut(self):
        fast = {t.pk: (t.free_seats, t.is_full) for t in self.upcoming().for_list()}
        slow = {t.pk: (t.free_seats, t.is_full) for t in Trip.objects.filter(pk__in=fast)}
        self.assertEqual(fast, slow)
        self.assertEqual(fast[self.trips[0].pk], (2, False))
        self.assertEqual(fast[self.trips[1].pk], (0, True))
        self.assertEqual(fast[self.trips[2].pk], (4, False))  # cancelled booking: seats are free again

    def test_booked_seats_are_not_multiplied_by_the_rating_joins(self):
        # The driver has 2 reviews. A careless join would count the 2 booked seats twice.
        first = self.upcoming().for_list().get(pk=self.trips[0].pk)
        self.assertEqual(first.booked_seats, 2)
        self.assertEqual((first.driver_rating, first.driver_review_count), (4.0, 2))

    def test_a_trip_without_bookings_has_zero_booked_seats(self):
        self.assertEqual(self.upcoming().for_list().get(pk=self.trips[5].pk).booked_seats, 0)

    def test_it_can_be_combined_with_search_and_sorting_and_still_costs_one_query(self):
        with self.assertNumQueries(1):
            result = list(self.upcoming().search(to_city="city").sorted_by("cheapest").for_list())
            read_everything_a_card_shows(result)
        self.assertEqual(len(result), 6)

    def test_calling_it_twice_is_safe(self):
        self.assertEqual(self.upcoming().for_list().for_list().count(), 6)

    def test_the_plain_property_still_works_for_a_single_trip(self):
        trip = Trip.objects.get(pk=self.trips[0].pk)  # no annotation: asks the database itself
        self.assertEqual(trip.booked_seats, 2)


class BookingListQueryTests(TestCase):
    def test_my_bookings_page_loads_trip_driver_and_review_in_one_query(self):
        anna = make_user("anna", role=User.Role.PASSENGER)
        for i in range(4):
            booking = make_booking(make_trip(to_city=f"City{i}", departure=timezone.now() - timedelta(days=1)), anna)
            if i % 2:
                Review.objects.create(booking=booking, rating=5)
        with self.assertNumQueries(1):
            rows = [(b.trip.route, b.trip.driver.username, b.has_review, b.can_be_reviewed)
                    for b in Booking.objects.filter(passenger=anna).for_list()]
        self.assertEqual(sorted(r[2] for r in rows), [False, False, True, True])
