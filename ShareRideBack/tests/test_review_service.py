from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from rides.models import Booking, Review
from rides.services import ReviewService

from .helpers import make_booking, make_trip, make_user


class ReviewServiceTests(TestCase):
    def setUp(self):
        self.driver = make_user("driver", role=User.Role.DRIVER)
        self.passenger = make_user("pax", role=User.Role.PASSENGER)
        self.past_trip = make_trip(
            self.driver, departure=timezone.now() - timedelta(days=1)
        )
        self.booking = make_booking(self.past_trip, self.passenger)

    def test_review_is_created_for_a_finished_ride(self):
        review = ReviewService.create(
            booking=self.booking,
            passenger=self.passenger,
            rating=5,
            comment="  Great driver!  ",
        )

        self.assertEqual(review.rating, 5)
        self.assertEqual(review.comment, "Great driver!")
        self.assertEqual(self.booking.review, review)

    def test_comment_is_optional(self):
        review = ReviewService.create(
            booking=self.booking, passenger=self.passenger, rating=4
        )
        self.assertEqual(review.comment, "")

    def test_only_one_review_per_booking(self):
        ReviewService.create(booking=self.booking, passenger=self.passenger, rating=5)

        with self.assertRaisesMessage(ValidationError, "already reviewed"):
            ReviewService.create(
                booking=self.booking, passenger=self.passenger, rating=3
            )

    def test_cannot_review_before_the_ride_happens(self):
        future_trip = make_trip(self.driver, departure=timezone.now() + timedelta(days=1))
        booking = make_booking(future_trip, self.passenger)

        with self.assertRaisesMessage(ValidationError, "after it has finished"):
            ReviewService.create(booking=booking, passenger=self.passenger, rating=5)

    def test_cancelled_booking_cannot_be_reviewed(self):
        booking = make_booking(
            self.past_trip, self.passenger, status=Booking.Status.CANCELLED
        )

        with self.assertRaisesMessage(ValidationError, "cancelled booking"):
            ReviewService.create(booking=booking, passenger=self.passenger, rating=4)

    def test_cannot_review_someone_elses_booking(self):
        other = make_user("other", role=User.Role.PASSENGER)

        with self.assertRaisesMessage(ValidationError, "own ride"):
            ReviewService.create(booking=self.booking, passenger=other, rating=4)

    def test_rating_must_be_between_one_and_five(self):
        for rating in (0, 6, -2, "five", None):
            with self.subTest(rating=rating), self.assertRaises(ValidationError):
                ReviewService.create(
                    booking=self.booking, passenger=self.passenger, rating=rating
                )
        self.assertFalse(Review.objects.exists())
