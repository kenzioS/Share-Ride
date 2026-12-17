"""Reusable questions we can ask the database about trips.

INHERITANCE: TripQuerySet extends Django's QuerySet, so every normal query method
(filter, order_by, count, ...) still works, and we add our own on top.
Because each method returns a queryset, they can be chained:

    Trip.objects.search(from_city="bishkek").sorted_by("cheapest")
"""
from django.db import models
from django.db.models import Avg, Count, F, IntegerField, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce

# One place that defines every sort option: key -> (label for the user, database ordering).
# The filter form builds its drop-down from this, so a new option is added here only.
TRIP_SORTING = {
    "earliest": ("Earliest first", ("departure",)),
    "cheapest": ("Cheapest first", ("price_per_seat", "departure")),
    # Drivers without reviews go last (nulls_last), otherwise "no rating" would beat "5 stars".
    "best_rated": ("Best rated driver", (F("driver_rating").desc(nulls_last=True), "departure")),
}


class TripQuerySet(models.QuerySet):
    def with_rating(self):
        """Add driver_rating (average, or None) and driver_review_count to every trip.

        The rating is CALCULATED from reviews, never stored, so it is always up to date.
        Path: trip -> driver -> all of that driver's trips -> bookings -> review.
        Safe to call twice: the second call changes nothing.
        """
        if "driver_rating" in self.query.annotations:
            return self
        return self.annotate(
            driver_rating=Avg("driver__trips__bookings__review__rating"),
            driver_review_count=Count("driver__trips__bookings__review", distinct=True),
        )

    def with_seats(self):
        """Add the number of booked seats to every trip, inside the SAME query.

        Without this, each trip card asks the database "how many seats are booked?" separately:
        20 trips = 21 queries. With it, the answer arrives together with the trips.
        A subquery is used (not a join) so the number cannot be multiplied by the rating's joins.
        The number is a snapshot from the moment the list was loaded: use it to DISPLAY lists.
        """
        if "booked_seats_annotated" in self.query.annotations:
            return self
        from rides.models import Booking  # imported here because models.py imports this file

        confirmed = (
            Booking.objects.filter(trip=OuterRef("pk"), status=Booking.Status.CONFIRMED)
            .order_by()
            .values("trip")
            .annotate(total=Sum("seats"))
            .values("total")
        )
        return self.annotate(booked_seats_annotated=Coalesce(Subquery(confirmed, output_field=IntegerField()), 0))

    def available(self):
        """Only trips that still have at least one free seat."""
        return self.with_seats().filter(booked_seats_annotated__lt=F("total_seats"))

    def for_list(self):
        """Everything a trip list page needs in ONE query: the driver, the rating and the booked seats."""
        return self.select_related("driver").with_rating().with_seats()

    def search(self, from_city="", to_city="", date=None):
        """Filter by departure city, destination city and/or day.

        City names match anywhere in the name, ignoring upper/lower case ("bish" finds "Bishkek").
        Empty values are ignored, so a search form can pass its fields as they are.
        """
        queryset = self
        if from_city and from_city.strip():
            queryset = queryset._name_contains("from_city", from_city)
        if to_city and to_city.strip():
            queryset = queryset._name_contains("to_city", to_city)
        if date:
            queryset = queryset.filter(departure__date=date)
        return queryset

    def sorted_by(self, key=None):
        """Order by one of TRIP_SORTING. An empty or unknown key means 'earliest'."""
        _label, ordering = TRIP_SORTING.get(key) or TRIP_SORTING["earliest"]
        return self.with_rating().order_by(*ordering)

    def _name_contains(self, field, text):
        text = text.strip()
        if text.isascii():
            return self.filter(**{f"{field}__icontains": text})
        # SQLite's own case-insensitive LIKE only understands English letters, so "бишкек"
        # would NOT find "Бишкек". For non-English text we compare in Python and filter by id.
        needle = text.casefold()
        matching = [pk for pk, value in self.order_by().values_list("pk", field) if needle in value.casefold()]
        return self.filter(pk__in=matching)


class BookingQuerySet(models.QuerySet):
    def for_list(self):
        """For the 'my bookings' page: the trip, its driver and the review arrive in the same query."""
        return self.select_related("trip__driver", "review")


class ReviewQuerySet(models.QuerySet):
    def for_driver(self, driver):
        """Every review a driver has received, whichever of their trips it belongs to."""
        return self.filter(booking__trip__driver=driver)

    def latest_for_driver(self, driver, limit=5):
        """The newest reviews of a driver, with the reviewer's name loaded in the same query."""
        return self.for_driver(driver).select_related("booking__passenger").order_by("-created_at", "-id")[:limit]
