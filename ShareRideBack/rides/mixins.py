"""Reusable permission rules for the trip views.

ENCAPSULATION: each rule lives in one small class. A view says WHAT it needs
(`class TripUpdateView(TripOwnerMixin, UpdateView)`)

INHERITANCE: TripOwnerMixin extends DriverRequiredMixin, so it first checks
"is this a logged-in driver?" and then adds "is it THEIR trip?".

Behaviour (the same for every view that uses them):
    anonymous user          -> redirected to the login page
    logged in, not allowed  -> 403 page
"""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


class DriverRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Only logged-in users with the driver role may use the view."""

    def test_func(self) -> bool:
        return self.request.user.is_driver


class TripOwnerMixin(DriverRequiredMixin):
    """Only the driver who created the trip may use the view.

    Use it on views that have get_object() returning a Trip (edit, delete).
    """

    def test_func(self) -> bool:
        if not super().test_func():
            return False
        trip = self.get_object()
        return trip.driver_id == self.request.user.pk
    
    
class PassengerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
     """Only logged-in users with the passenger role may use the view."""

     def test_func(self) -> bool:
        return self.request.user.is_passenger
