from django.contrib import admin

from rides.models import Booking, Review, Trip


class BookingInline(admin.TabularInline):
    """The bookings of a trip, shown inside the trip's own page."""

    model = Booking
    extra = 0
    fields = ("passenger", "seats", "total_price", "pricing_plan", "status")
    readonly_fields = fields
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False  # bookings are made through the site, so every rule is checked


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ("route", "car_brand", "departure", "price_per_seat", "free_seats_display", "total_seats", "driver", "status")
    list_filter = ("status", "from_city", "to_city", "car_brand")
    search_fields = ("from_city", "to_city", "car_brand", "driver__username")
    date_hierarchy = "departure"
    inlines = [BookingInline]

    def get_queryset(self, request):
        return super().get_queryset(request).for_list()  # one query for the whole page, not one per trip

    @admin.display(description="Free seats")
    def free_seats_display(self, trip):
        return trip.free_seats


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("passenger", "trip", "seats", "total_price", "pricing_plan", "status", "created_at")
    list_filter = ("status", "pricing_plan")
    search_fields = ("passenger__username", "trip__from_city", "trip__to_city")
    list_select_related = ("passenger", "trip")


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("rating", "driver_name", "passenger_name", "comment", "created_at")
    list_filter = ("rating",)
    search_fields = ("comment", "booking__passenger__username", "booking__trip__driver__username")
    list_select_related = ("booking__passenger", "booking__trip__driver")

    @admin.display(description="Driver")
    def driver_name(self, review):
        return review.driver

    @admin.display(description="Passenger")
    def passenger_name(self, review):
        return review.passenger
