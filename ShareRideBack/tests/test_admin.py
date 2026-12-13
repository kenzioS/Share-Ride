from io import StringIO

from django.conf import settings
from django.contrib import admin
from django.core.management import call_command
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import User
from rides.models import Booking, Review, Trip

from .helpers import make_trip


class AdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())

    def setUp(self):
        self.client.force_login(User.objects.get(username="admin"))

    def changelist(self, model):
        return reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist")

    def test_static_url_is_configured(self):
        # Without STATIC_URL, the admin and every template that uses {% static %} crash.
        self.assertTrue(settings.STATIC_URL, "Add  STATIC_URL = 'static/'  to config/settings.py (ask BE1)")

    def test_every_model_is_registered(self):
        for model in (User, Trip, Booking, Review):
            self.assertIn(model, admin.site._registry, model.__name__)

    def test_visitors_who_are_not_logged_in_are_sent_to_the_admin_login(self):
        self.client.logout()
        for model in (User, Trip, Booking, Review):
            response = self.client.get(self.changelist(model))
            self.assertEqual(response.status_code, 302)
            self.assertIn("/admin/login/", response["Location"])

    def test_ordinary_users_cannot_open_the_admin(self):
        self.client.force_login(User.objects.get(username="aibek"))
        self.assertEqual(self.client.get(self.changelist(Trip)).status_code, 302)

    def test_the_admin_can_open_every_list_page(self):
        for model in (User, Trip, Booking, Review):
            self.assertEqual(self.client.get(self.changelist(model)).status_code, 200, model.__name__)

    def test_trip_list_shows_free_seats_and_the_agreed_columns(self):
        page = self.client.get(self.changelist(Trip)).content.decode()
        for column in ("Free seats", "Price per seat", "Departure", "Driver", "Status"):
            self.assertIn(column, page)

    def test_trips_can_be_found_by_city_and_filtered_by_status(self):
        page = self.client.get(self.changelist(Trip), {"q": "Karakol"}).content.decode()
        self.assertIn("Bishkek → Karakol", page)  # look at the result rows (the side filter lists every city)
        self.assertNotIn("Bishkek → Naryn", page)
        make_trip(status=Trip.Status.CANCELLED, to_city="Issyk-Kul")
        cancelled = self.client.get(self.changelist(Trip), {"status__exact": "cancelled"}).content.decode()
        self.assertIn("Bishkek → Issyk-Kul", cancelled)
        self.assertNotIn("Bishkek → Karakol", cancelled)

    def test_bookings_and_reviews_can_be_filtered(self):
        page = self.client.get(self.changelist(Booking), {"status__exact": "cancelled"}).content.decode()
        self.assertIn("cholpon", page)
        reviews = self.client.get(self.changelist(Review), {"rating__exact": "3"}).content.decode()
        self.assertIn("music was too loud", reviews)

    def test_users_can_be_filtered_by_role_and_found_by_phone(self):
        drivers = self.client.get(self.changelist(User), {"role__exact": "driver"}).content.decode()
        self.assertIn("aibek", drivers)
        self.assertNotIn("aigerim", drivers)
        by_phone = self.client.get(self.changelist(User), {"q": "777 888"}).content.decode()
        self.assertIn("bektur", by_phone)

    def test_the_trip_page_lists_its_bookings_read_only(self):
        trip = Trip.objects.get(to_city="Jalal-Abad")
        page = self.client.get(reverse("admin:rides_trip_change", args=[trip.pk])).content.decode()
        self.assertIn("aigerim", page)
        self.assertIn('name="bookings-MAX_NUM_FORMS" value="0"', page)  # no new bookings can be added here

    def test_the_trip_list_does_not_ask_one_question_per_trip(self):
        url = self.changelist(Trip)
        self.client.get(url)  # warm up (sessions, content types)
        with CaptureQueriesContext(connection) as small:
            self.client.get(url)
        for i in range(10):
            make_trip(to_city=f"Extra{i}")
        with CaptureQueriesContext(connection) as large:
            self.client.get(url)
        self.assertEqual(len(small), len(large))
