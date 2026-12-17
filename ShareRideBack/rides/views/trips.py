"""Pages for trips (Django templates).

REQUEST FLOW:  URL  ->  view  ->  form / service  ->  model  ->  template.
A view only decides WHAT to show or WHICH object to call. The rules themselves
live in the forms (input rules), TripService / BookingService (business rules)
and the models (data rules).
"""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, TemplateView, UpdateView
from django.views.generic.detail import SingleObjectMixin

from rides.forms import BookingForm, ReviewForm, TripFilterForm, TripForm
from rides.mixins import DriverRequiredMixin, PassengerRequiredMixin, TripOwnerMixin
from rides.models import Booking, Review, Trip
from rides.services import BookingService, ReviewService
from rides.trip_service import TripService


def upcoming_open_trips():
    """Trips a passenger can still book: open, upcoming and with a free seat."""
    return (
        Trip.objects.with_rating()
        .select_related("driver")
        .available()
        .filter(status=Trip.Status.OPEN, departure__gt=timezone.now())
    )


def show_errors(request, error: ValidationError):
    """Show every message of a ValidationError as a red message on the page."""
    for text in error.messages:
        messages.error(request, text)


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = TripFilterForm(self.request.GET or None)
        context["upcoming_trips"] = list(
            upcoming_open_trips().order_by("departure")[:6]
        )
        context["popular_routes"] = [
            {"from": "Bishkek", "to": "Osh"},
            {"from": "Bishkek", "to": "Karakol"},
            {"from": "Bishkek", "to": "Jalal-Abad"},
            {"from": "Osh", "to": "Bishkek"},
            {"from": "Bishkek", "to": "Naryn"},
            {"from": "Karakol", "to": "Bishkek"},
        ]
        context["latest_reviews"] = list(
            Review.objects.select_related(
                "booking__passenger",
                "booking__trip",
            ).order_by("-created_at", "-id")[:6]
        )
        return context


class TripListView(ListView):
    """Search, filter and sort. The search is sent with GET, so the URL can be shared."""

    template_name = "trip_list.html"
    context_object_name = "trips"

    def get_queryset(self):
        self.search_form = TripFilterForm(self.request.GET)
        return self.search_form.apply(upcoming_open_trips())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = self.search_form  # keeps the values the user typed
        context["result_count"] = len(context["trips"])
        return context


class TripDetailView(DetailView):
    template_name = "trip_detail.html"
    context_object_name = "trip"
    queryset = Trip.objects.with_rating().select_related("driver")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user, trip = self.request.user, self.object
        context["is_owner"] = user.is_authenticated and trip.driver_id == user.pk
        context["can_book"] = user.is_authenticated and user.is_passenger and trip.is_bookable
        context["booking_form"] = BookingForm()
        return context


class TripCreateView(DriverRequiredMixin, CreateView):
    form_class = TripForm
    template_name = "trip_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # Ask for the car brand only until the driver's account has one.
        kwargs["ask_car_brand"] = not self.request.user.car_brand.strip()
        return kwargs

    def form_valid(self, form):
        form.instance.driver = self.request.user  # never taken from the page
        if self.request.user.car_brand.strip():
            form.instance.car_brand = self.request.user.car_brand.strip()
        else:
            brand = form.cleaned_data["car_brand"].strip()
            self.request.user.car_brand = brand
            self.request.user.save(update_fields=["car_brand"])
            form.instance.car_brand = brand
        response = super().form_valid(form)
        messages.success(self.request, "Your ride is published.")
        return response

    def get_success_url(self):
        return reverse("my_trips")


class TripUpdateView(TripOwnerMixin, UpdateView):
    model = Trip
    form_class = TripForm
    template_name = "trip_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["ask_car_brand"] = False  # car brand is edited only in the profile
        return kwargs

    def _locked(self):
        """A cancelled or departed trip cannot be edited any more."""
        trip = self.get_object()
        if trip.is_cancelled or trip.is_past:
            messages.error(self.request, "A cancelled or finished ride cannot be edited.")
            return redirect("trip_detail", pk=trip.pk)
        return None

    def get(self, request, *args, **kwargs):
        return self._locked() or super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        return self._locked() or super().post(request, *args, **kwargs)

    def form_valid(self, form):
        # The car brand belongs to the driver's account, not to the trip form.
        if self.request.user.car_brand.strip():
            form.instance.car_brand = self.request.user.car_brand.strip()
        response = super().form_valid(form)
        messages.success(self.request, "Your ride is updated.")
        return response

    def get_success_url(self):
        return reverse("trip_detail", args=[self.object.pk])


class TripCancelView(TripOwnerMixin, SingleObjectMixin, View):
    """POST only: cancel the trip together with its bookings."""

    model = Trip
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        trip = self.get_object()
        try:
            cancelled = TripService.cancel(trip=trip, driver=request.user)
        except ValidationError as error:
            show_errors(request, error)
        else:
            messages.success(request, f"The ride is cancelled ({cancelled} booking(s) cancelled).")
        return redirect("my_trips")


class TripDeleteView(TripOwnerMixin, DeleteView):
    """Asks for confirmation (GET), deletes on POST, but only if nobody booked."""

    model = Trip
    template_name = "trip_confirm_delete.html"
    context_object_name = "trip"
    success_url = reverse_lazy("my_trips")

    def form_valid(self, form):
        try:
            TripService.delete(trip=self.object, driver=self.request.user)
        except ValidationError as error:
            show_errors(self.request, error)
            return redirect("trip_detail", pk=self.object.pk)
        messages.success(self.request, "The ride is deleted.")
        return redirect(self.success_url)


class MyTripsView(DriverRequiredMixin, TemplateView):
    template_name = "my_trips.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        mine = self.request.user.trips.all()
        now = timezone.now()
        context["upcoming_trips"] = mine.filter(departure__gte=now).order_by("departure")
        context["past_trips"] = mine.filter(departure__lt=now).order_by("-departure")
        return context


class TripBookView(PassengerRequiredMixin, View):
    """POST only: the 'Confirm booking' button on the trip page.

    The rules are in BookingService, shared with the JSON API.
    """

    http_method_names = ["post"]

    def post(self, request, pk):
        trip = get_object_or_404(Trip, pk=pk)
        form = BookingForm(request.POST)
        if form.is_valid():
            try:
                booking = BookingService.book(
                    trip=trip, passenger=request.user, seats=form.cleaned_data["seats"]
                )
            except ValidationError as error:
                show_errors(request, error)
            else:
                messages.success(
                    request,
                    f"Booked {booking.seats} seat(s) on {trip.route}. Total: {booking.total_price:.0f} KGS.",
                )
        else:
            messages.error(request, "Please enter a whole number of seats, 1 or more.")
        return redirect("trip_detail", pk=trip.pk)


class ReviewPageView(PassengerRequiredMixin, FormView):
    """The 'Rate driver' page. The rules are in ReviewService, shared with the JSON API."""

    template_name = "bookings/review_form.html"
    form_class = ReviewForm
    success_url = reverse_lazy("my_bookings")

    def get_booking(self):
        # Filtering by passenger means someone else's booking is a 404.
        return get_object_or_404(
            Booking.objects.select_related("trip__driver"),
            pk=self.kwargs["pk"],
            passenger=self.request.user,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["booking"] = self.get_booking()
        return context

    def form_valid(self, form):
        try:
            ReviewService.create(
                booking=self.get_booking(), passenger=self.request.user, **form.cleaned_data
            )
        except ValidationError as error:
            show_errors(self.request, error)
        else:
            messages.success(self.request, "Thank you for your review.")
        return redirect(self.success_url)
