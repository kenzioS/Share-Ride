"""Pages of the site (HTML). Names have no namespace because the templates use them as 'trip_list' etc.

The JSON API is in rides/urls/__init__.py and is mounted under /api/.
"""
from django.urls import path

from rides import views

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("trips/", views.TripListView.as_view(), name="trip_list"),
    path("trips/new/", views.TripCreateView.as_view(), name="trip_create"),
    path("trips/mine/", views.MyTripsView.as_view(), name="my_trips"),
    path("trips/<int:pk>/", views.TripDetailView.as_view(), name="trip_detail"),
    path("trips/<int:pk>/edit/", views.TripUpdateView.as_view(), name="trip_edit"),
    path("trips/<int:pk>/delete/", views.TripDeleteView.as_view(), name="trip_delete"),
    path("trips/<int:pk>/cancel/", views.TripCancelView.as_view(), name="trip_cancel"),
    path("trips/<int:pk>/book/", views.TripBookView.as_view(), name="trip_book"),
]
