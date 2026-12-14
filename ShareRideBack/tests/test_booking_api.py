import json
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from rides.models import Booking, Review
from tests.helpers import make_booking, make_trip, make_user


class BookingApiTests(TestCase):
    def setUp(self):
        self.driver = make_user("driver", role=User.Role.DRIVER)
        self.passenger = make_user("pax", role=User.Role.PASSENGER)
        self.trip = make_trip(self.driver, total_seats=4)

    def post_json(self, url, data):
        return self.client.post(
            url, data=json.dumps(data), content_type="application/json"
        )

    def test_anonymous_user_gets_401(self):
        response = self.client.get(reverse("rides:booking-list"))
        self.assertEqual(response.status_code, 401)

    def test_driver_cannot_use_passenger_endpoints(self):
        self.client.force_login(self.driver)
        response = self.post_json(
            reverse("rides:booking-create", args=[self.trip.pk]), {"seats": 1}
        )
        self.assertEqual(response.status_code, 403)

    def test_passenger_can_book_seats(self):
        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-create", args=[self.trip.pk]), {"seats": 2}
        )

        self.assertEqual(response.status_code, 201)
        body = response.json()["booking"]
        self.assertEqual(body["seats"], 2)
        self.assertEqual(body["status"], Booking.Status.CONFIRMED)
        self.assertEqual(body["total_price"], "1000.00")
        self.assertEqual(body["trip"]["id"], self.trip.pk)
        self.assertTrue(body["can_cancel"])
        self.assertFalse(body["can_review"])
        self.assertEqual(self.trip.free_seats, 2)

    def test_three_seats_are_returned_with_the_group_discount(self):
        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-create", args=[self.trip.pk]), {"seats": 3}
        )

        self.assertEqual(response.status_code, 201)
        body = response.json()["booking"]
        self.assertEqual(body["total_price"], "1350.00")
        self.assertEqual(body["pricing_plan"], "Group discount")

    def test_form_encoded_body_also_works(self):
        self.client.force_login(self.passenger)
        response = self.client.post(
            reverse("rides:booking-create", args=[self.trip.pk]), {"seats": "1"}
        )
        self.assertEqual(response.status_code, 201)

    def test_bad_seat_count_returns_400_with_field_errors(self):
        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-create", args=[self.trip.pk]), {"seats": 0}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("seats", response.json()["errors"])

    def test_overbooking_returns_400(self):
        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-create", args=[self.trip.pk]), {"seats": 99}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("seats", response.json()["errors"])
        self.assertFalse(Booking.objects.exists())

    def test_unknown_trip_returns_404(self):
        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-create", args=[9999]), {"seats": 1}
        )
        self.assertEqual(response.status_code, 404)

    def test_malformed_json_returns_400(self):
        self.client.force_login(self.passenger)
        response = self.client.post(
            reverse("rides:booking-create", args=[self.trip.pk]),
            data="{not json",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_list_contains_only_my_bookings(self):
        other = make_user("other", role=User.Role.PASSENGER)
        make_booking(self.trip, other)
        mine = make_booking(self.trip, self.passenger)

        self.client.force_login(self.passenger)
        response = self.client.get(reverse("rides:booking-list"))

        self.assertEqual(response.status_code, 200)
        ids = [b["id"] for b in response.json()["bookings"]]
        self.assertEqual(ids, [mine.pk])

    def test_cancelling_my_booking_frees_the_seat(self):
        booking = make_booking(self.trip, self.passenger, seats=2)

        self.client.force_login(self.passenger)
        response = self.client.post(
            reverse("rides:booking-cancel", args=[booking.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["booking"]["status"], Booking.Status.CANCELLED)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.assertEqual(self.trip.free_seats, 4)

    def test_cancelling_someone_elses_booking_returns_404(self):
        other = make_user("other", role=User.Role.PASSENGER)
        booking = make_booking(self.trip, other)

        self.client.force_login(self.passenger)
        response = self.client.post(
            reverse("rides:booking-cancel", args=[booking.pk])
        )

        self.assertEqual(response.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)

    def test_cancelling_twice_returns_400(self):
        booking = make_booking(self.trip, self.passenger)
        self.client.force_login(self.passenger)
        url = reverse("rides:booking-cancel", args=[booking.pk])
        self.client.post(url)

        response = self.client.post(url)
        self.assertEqual(response.status_code, 400)


class ReviewApiTests(TestCase):
    def setUp(self):
        self.driver = make_user("driver", role=User.Role.DRIVER)
        self.passenger = make_user("pax", role=User.Role.PASSENGER)
        self.past_trip = make_trip(
            self.driver, departure=timezone.now() - timedelta(days=2)
        )
        self.booking = make_booking(self.past_trip, self.passenger)

    def post_json(self, url, data):
        return self.client.post(
            url, data=json.dumps(data), content_type="application/json"
        )

    def test_passenger_can_review_a_finished_ride(self):
        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-review", args=[self.booking.pk]),
            {"rating": 5, "comment": "Smooth ride"},
        )

        self.assertEqual(response.status_code, 201)
        review = response.json()["review"]
        self.assertEqual(review["rating"], 5)
        self.assertEqual(review["comment"], "Smooth ride")
        self.assertEqual(review["booking_id"], self.booking.pk)
        self.assertTrue(Review.objects.filter(booking=self.booking).exists())

    def test_review_cannot_be_left_before_the_ride(self):
        future_trip = make_trip(
            self.driver, departure=timezone.now() + timedelta(days=2)
        )
        booking = make_booking(future_trip, self.passenger)

        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-review", args=[booking.pk]), {"rating": 5}
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Review.objects.exists())

    def test_invalid_rating_returns_400(self):
        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-review", args=[self.booking.pk]), {"rating": 10}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("rating", response.json()["errors"])

    def test_duplicate_review_returns_400(self):
        self.client.force_login(self.passenger)
        url = reverse("rides:booking-review", args=[self.booking.pk])
        self.post_json(url, {"rating": 5})

        response = self.post_json(url, {"rating": 3})
        self.assertEqual(response.status_code, 400)

    def test_cannot_review_another_passengers_booking(self):
        other = make_user("other", role=User.Role.PASSENGER)
        booking = make_booking(self.past_trip, other)

        self.client.force_login(self.passenger)
        response = self.post_json(
            reverse("rides:booking-review", args=[booking.pk]), {"rating": 5}
        )

        self.assertEqual(response.status_code, 404)

    def test_trip_reviews_are_listed(self):
        Review.objects.create(booking=self.booking, rating=4, comment="Good")

        self.client.force_login(self.passenger)
        response = self.client.get(
            reverse("rides:trip-reviews", args=[self.past_trip.pk])
        )

        self.assertEqual(response.status_code, 200)
        reviews = response.json()["reviews"]
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0]["rating"], 4)
