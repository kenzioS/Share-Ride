"""Website URLs. Kept separate from the JSON API URLs in ``rides.urls``."""
from django.urls import path

from rides.views import pages

urlpatterns = [
    path("trips/", pages.TripListView.as_view(), name="trip_list"),
    path("trips/new/", pages.TripCreateView.as_view(), name="trip_create"),
    path("trips/mine/", pages.MyTripsView.as_view(), name="my_trips"),
    path("trips/<int:pk>/", pages.TripDetailView.as_view(), name="trip_detail"),
    path("trips/<int:pk>/book/", pages.TripBookView.as_view(), name="trip_book"),
    path("trips/<int:pk>/cancel/", pages.TripCancelView.as_view(), name="trip_cancel"),
    path("bookings/mine/", pages.MyBookingsView.as_view(), name="my_bookings"),
    path(
        "bookings/<int:pk>/cancel/",
        pages.BookingCancelPageView.as_view(),
        name="booking_cancel",
    ),
]
