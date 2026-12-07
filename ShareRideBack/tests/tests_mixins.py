from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.views import View
from django.views.generic.detail import SingleObjectMixin

from accounts.models import User
from rides.mixins import DriverRequiredMixin, TripOwnerMixin
from rides.models import Trip
from tests.helpers import make_trip, make_user


class DriverOnlyView(DriverRequiredMixin, View):
    def get(self, request):
        return HttpResponse("ok")


class OwnerOnlyView(TripOwnerMixin, SingleObjectMixin, View):
    model = Trip

    def get(self, request, pk):
        return HttpResponse("ok")


class MixinTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.driver = make_user("driver1")
        self.other_driver = make_user("driver2")
        self.passenger = make_user("passenger1", role=User.Role.PASSENGER)
        self.trip = make_trip(driver=self.driver)

    def request_as(self, user):
        request = self.factory.get("/x/")
        request.user = user
        return request

    def test_anonymous_is_redirected_to_login(self):
        response = DriverOnlyView.as_view()(self.request_as(AnonymousUser()))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_passenger_gets_403_on_driver_view(self):
        with self.assertRaises(PermissionDenied):
            DriverOnlyView.as_view()(self.request_as(self.passenger))

    def test_driver_can_use_driver_view(self):
        response = DriverOnlyView.as_view()(self.request_as(self.driver))
        self.assertEqual(response.status_code, 200)

    def test_owner_can_use_owner_view(self):
        response = OwnerOnlyView.as_view()(self.request_as(self.driver), pk=self.trip.pk)
        self.assertEqual(response.status_code, 200)

    def test_other_driver_gets_403_on_owner_view(self):
        with self.assertRaises(PermissionDenied):
            OwnerOnlyView.as_view()(self.request_as(self.other_driver), pk=self.trip.pk)

    def test_passenger_gets_403_on_owner_view(self):
        with self.assertRaises(PermissionDenied):
            OwnerOnlyView.as_view()(self.request_as(self.passenger), pk=self.trip.pk)

    def test_anonymous_is_redirected_on_owner_view(self):
        response = OwnerOnlyView.as_view()(self.request_as(AnonymousUser()), pk=self.trip.pk)
        self.assertEqual(response.status_code, 302)