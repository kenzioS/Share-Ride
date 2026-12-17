"""HTML pages for browsing, offering and managing rides.

The JSON endpoints live in ``bookings.py``. These views render the normal
Django templates and reuse the same forms and services, so the business rules
are not duplicated between the API and the website.
"""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, TemplateView

from rides.forms import BookingForm, TripFilterForm, TripForm
from rides.mixins import DriverRequiredMixin
from rides.models import Booking, Trip
from rides.services import BookingService
from rides.trip_service import TripService


def open_trips():
    """Rides passengers can still book, with driver ratings attached."""
    return Trip.objects.filter(
        status=Trip.Status.OPEN,
        departure__gt=timezone.now(),
    ).with_rating().available()


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        search_form = TripFilterForm(self.request.GET)
        context["search_form"] = search_form
        context["upcoming_trips"] = list(search_form.apply(open_trips())[:6])
        return context


class TripListView(TemplateView):
    template_name = "trip_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        search_form = TripFilterForm(self.request.GET)
        trips = list(search_form.apply(open_trips()))
        context.update(
            search_form=search_form,
            trips=trips,
            result_count=len(trips),
        )
        return context


class TripDetailView(TemplateView):
    template_name = "trip_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        trip = get_object_or_404(
            Trip.objects.with_rating().select_related("driver"),
            pk=kwargs["pk"],
        )
        user = self.request.user
        is_owner = user.is_authenticated and trip.driver_id == user.pk

        context.update(
            trip=trip,
            is_owner=is_owner,
            booking_form=BookingForm(),
            can_book=(
                user.is_authenticated
                and user.is_passenger
                and not is_owner
                and not trip.is_cancelled
                and not trip.is_past
                and not trip.is_full
            ),
        )
        return context


class TripCreateView(DriverRequiredMixin, CreateView):
    model = Trip
    form_class = TripForm
    template_name = "trip_form.html"

    def form_valid(self, form):
        # The driver is never a form field, so it cannot be forged in the page.
        form.instance.driver = self.request.user
        response = super().form_valid(form)
        messages.success(
            self.request,
            f"Your ride from {self.object.from_city} to {self.object.to_city} "
            "is now online.",
        )
        return response

    def get_success_url(self):
        return reverse("my_trips")


class MyTripsView(DriverRequiredMixin, TemplateView):
    template_name = "my_trips.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        trips = list(
            Trip.objects.filter(driver=self.request.user)
            .with_rating()
            .order_by("departure")
        )
        now = timezone.now()
        context["upcoming_trips"] = [trip for trip in trips if trip.departure >= now]
        context["past_trips"] = sorted(
            (trip for trip in trips if trip.departure < now),
            key=lambda trip: trip.departure,
            reverse=True,
        )
        return context


class TripCancelView(DriverRequiredMixin, View):
    """POST-only: a driver withdraws a ride they offered."""

    def post(self, request, pk):
        trip = get_object_or_404(Trip, pk=pk, driver=request.user)
        try:
            TripService.cancel(trip=trip, driver=request.user)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(
                request,
                f"Ride from {trip.from_city} to {trip.to_city} was cancelled.",
            )
        return redirect("my_trips")


class TripBookView(LoginRequiredMixin, View):
    """POST-only: a passenger books seats from the ride detail page."""

    def post(self, request, pk):
        trip = get_object_or_404(Trip, pk=pk)

        if not request.user.is_passenger:
            messages.error(request, "Only passengers can book seats.")
            return redirect("trip_detail", pk=pk)

        form = BookingForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Choose a valid number of seats.")
            return redirect("trip_detail", pk=pk)

        try:
            booking = BookingService.book(
                trip=trip,
                passenger=request.user,
                seats=form.cleaned_data["seats"],
            )
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(
                request,
                f"Booked {booking.seats} seat(s) on the ride from "
                f"{trip.from_city} to {trip.to_city}.",
            )
        return redirect("trip_detail", pk=pk)


class MyBookingsView(LoginRequiredMixin, TemplateView):
    template_name = "my_bookings.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_passenger:
            raise PermissionDenied("Only passengers have bookings.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        bookings = list(
            Booking.objects.filter(passenger=self.request.user)
            .select_related("trip", "trip__driver")
            .order_by("trip__departure")
        )
        now = timezone.now()
        context["upcoming_bookings"] = [
            booking for booking in bookings if booking.trip.departure >= now
        ]
        context["past_bookings"] = sorted(
            (booking for booking in bookings if booking.trip.departure < now),
            key=lambda booking: booking.trip.departure,
            reverse=True,
        )
        return context


class BookingCancelPageView(LoginRequiredMixin, View):
    """POST-only: a passenger cancels a booking from the website."""

    def post(self, request, pk):
        booking = get_object_or_404(
            Booking.objects.select_related("trip"),
            pk=pk,
            passenger=request.user,
        )
        try:
            BookingService.cancel(booking=booking, passenger=request.user)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(request, "Your booking was cancelled.")
        return redirect("my_bookings")


class NotificationReadView(LoginRequiredMixin, View):
    """POST-only: dismiss one popup notification."""

    def post(self, request, pk):
        updated = request.user.notifications.filter(pk=pk, is_read=False).update(
            is_read=True, updated_at=timezone.now()
        )
        return JsonResponse({"ok": True, "updated": updated})


class UnreadNotificationsView(LoginRequiredMixin, View):
    """JSON list used by the page to show new popups without a reload."""

    def get(self, request):
        notifications = request.user.notifications.filter(is_read=False)[:10]
        return JsonResponse(
            {
                "notifications": [
                    {
                        "id": note.pk,
                        "subject": note.subject,
                        "message": note.message,
                        "kind": note.kind,
                    }
                    for note in notifications
                ]
            }
        )
