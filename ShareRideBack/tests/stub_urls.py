"""A tiny URL table so template tests do not depend on the other people's views."""
from django.http import HttpResponse
from django.urls import path

urlpatterns = [path("my-bookings/", lambda request: HttpResponse("ok"), name="my_bookings")]
