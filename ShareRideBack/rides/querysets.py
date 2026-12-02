"""Reusable questions we can ask the database about trips.

INHERITANCE: TripQuerySet extends Django's QuerySet, so every normal query method
(filter, order_by, count, ...) still works, and we add our own on top.
Because each method returns a queryset, they can be chained:

    Trip.objects.search(from_city="bishkek").sorted_by("cheapest")
"""
from django.db import models
from django.db.models import Avg, Count, F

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
        #Add driver_rating (average, or None) and driver_review_count to every trip
        if "driver_rating" in self.query.annotations:
            return self
        return self.annotate(
            driver_rating=Avg("driver__trips__bookings__review__rating"),
            driver_review_count=Count("driver__trips__bookings__review", distinct=True),
        )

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
