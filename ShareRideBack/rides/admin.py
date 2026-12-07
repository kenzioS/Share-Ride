from django.contrib import admin

# Register your models here.
from django.contrib import admin
from rides.models import Trip, Booking, Review

admin.site.register(Trip)
admin.site.register(Booking)
admin.site.register(Review)