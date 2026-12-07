from django.urls import path

from rides import views

app_name = "rides"

urlpatterns = [
    path("bookings/", views.BookingListView.as_view(), name="booking-list"),
    path(
        "trips/<int:trip_id>/bookings/",
        views.BookingCreateView.as_view(),
        name="booking-create",
    ),
    path(
        "bookings/<int:booking_id>/cancel/",
        views.BookingCancelView.as_view(),
        name="booking-cancel",
    ),
    path(
        "bookings/<int:booking_id>/review/",
        views.ReviewCreateView.as_view(),
        name="booking-review",
    ),
    path(
        "trips/<int:trip_id>/reviews/",
        views.TripReviewListView.as_view(),
        name="trip-reviews",
    ),
]
