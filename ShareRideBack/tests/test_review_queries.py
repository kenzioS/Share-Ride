from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.models import Review

from .helpers import make_booking, make_trip, make_user


def review(driver, passenger, stars, comment="", days_ago=1):
    trip = make_trip(driver, departure=timezone.now() - timedelta(days=days_ago))
    return Review.objects.create(booking=make_booking(trip, passenger), rating=stars, comment=comment)


class ReviewQuerySetTests(TestCase):
    def setUp(self):
        self.driver, self.other = make_user("d1"), make_user("d2")
        self.passengers = [make_user(f"p{i}", role=User.Role.PASSENGER) for i in range(7)]

    def test_for_driver_returns_the_reviews_from_all_of_that_drivers_trips_only(self):
        mine = [review(self.driver, self.passengers[0], 5), review(self.driver, self.passengers[1], 4)]
        review(self.other, self.passengers[2], 1)
        self.assertEqual(set(Review.objects.for_driver(self.driver)), set(mine))

    def test_latest_first_and_limited(self):
        made = [review(self.driver, self.passengers[i], 5, comment=f"c{i}") for i in range(7)]
        latest = list(Review.objects.latest_for_driver(self.driver, limit=5))
        self.assertEqual(len(latest), 5)
        self.assertEqual([r.comment for r in latest], ["c6", "c5", "c4", "c3", "c2"])
        self.assertEqual(latest[0], made[-1])

    def test_default_limit_is_five(self):
        for i in range(7):
            review(self.driver, self.passengers[i], 5)
        self.assertEqual(len(Review.objects.latest_for_driver(self.driver)), 5)

    def test_the_reviewers_name_comes_in_the_same_query(self):
        review(self.driver, self.passengers[0], 5)
        review(self.driver, self.passengers[1], 3)
        with self.assertNumQueries(1):
            names = [r.passenger.username for r in Review.objects.latest_for_driver(self.driver)]
        self.assertEqual(sorted(names), ["p0", "p1"])

    def test_a_driver_without_reviews_gets_an_empty_result(self):
        self.assertEqual(list(Review.objects.latest_for_driver(self.driver)), [])
