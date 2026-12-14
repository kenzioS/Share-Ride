from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from rides.forms.trip_form import DATETIME_LOCAL
from rides.models import Trip
from tests.helpers import make_trip, make_user


class OfferRidePageTests(TestCase):
    def setUp(self):
        self.driver = make_user("driver1")
        self.passenger = make_user("passenger1", role=User.Role.PASSENGER)
        self.url = reverse("trip_create")

    def data(self, **overrides):
        when = timezone.localtime(timezone.now() + timedelta(days=3))
        values = {
            "from_city": "Bishkek",
            "to_city": "Osh",
            "car_brand": "Toyota Camry",
            "departure": when.strftime(DATETIME_LOCAL),
            "price_per_seat": "800",
            "total_seats": "3",
        }
        values.update(overrides)
        return values

    def test_login_is_required(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_passengers_cannot_offer_a_ride(self):
        self.client.force_login(self.passenger)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_driver_sees_the_form(self):
        self.client.force_login(self.driver)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Publish ride")

    def test_driver_can_publish_a_ride(self):
        self.client.force_login(self.driver)
        response = self.client.post(self.url, self.data())

        self.assertRedirects(response, reverse("my_trips"))
        trip = Trip.objects.get()
        self.assertEqual(trip.driver, self.driver)
        self.assertEqual(trip.status, Trip.Status.OPEN)

    def test_invalid_ride_is_not_saved(self):
        self.client.force_login(self.driver)
        response = self.client.post(self.url, self.data(to_city="Bishkek"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Trip.objects.exists())


class MyTripsPageTests(TestCase):
    def setUp(self):
        self.driver = make_user("driver1")
        self.other_driver = make_user("driver2")
        self.trip = make_trip(self.driver, from_city="Bishkek", to_city="Osh")
        self.other_trip = make_trip(self.other_driver, from_city="Naryn", to_city="Talas")

    def test_driver_sees_only_their_own_rides(self):
        self.client.force_login(self.driver)
        response = self.client.get(reverse("my_trips"))
        self.assertContains(response, "Bishkek")
        self.assertNotContains(response, "Naryn")

    def test_driver_can_cancel_an_upcoming_ride(self):
        self.client.force_login(self.driver)
        response = self.client.post(reverse("trip_cancel", args=[self.trip.pk]))

        self.assertRedirects(response, reverse("my_trips"))
        self.trip.refresh_from_db()
        self.assertEqual(self.trip.status, Trip.Status.CANCELLED)

    def test_driver_cannot_cancel_someone_elses_ride(self):
        self.client.force_login(self.other_driver)
        response = self.client.post(reverse("trip_cancel", args=[self.trip.pk]))

        self.assertEqual(response.status_code, 404)
        self.trip.refresh_from_db()
        self.assertEqual(self.trip.status, Trip.Status.OPEN)

    def test_past_ride_cannot_be_cancelled(self):
        past = make_trip(
            self.driver,
            from_city="Osh",
            to_city="Bishkek",
            departure=timezone.now() - timedelta(days=1),
        )
        self.client.force_login(self.driver)
        response = self.client.post(reverse("trip_cancel", args=[past.pk]))

        self.assertRedirects(response, reverse("my_trips"))
        past.refresh_from_db()
        self.assertEqual(past.status, Trip.Status.OPEN)
