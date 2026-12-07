"""Search and sort form for the trip list (sent with GET, so the URL can be shared)."""
from django import forms

from rides.querysets import TRIP_SORTING


class TripFilterForm(forms.Form):
    from_city = forms.CharField(label="From", required=False, max_length=100)
    to_city = forms.CharField(label="To", required=False, max_length=100)
    date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    # Built from TRIP_SORTING, so a new sort option appears here without editing this file.
    sort = forms.ChoiceField(
        label="Sort by",
        required=False,
        choices=[(key, label) for key, (label, _ordering) in TRIP_SORTING.items()],
    )

    def apply(self, queryset):
        """Return the trips that match the search, in the chosen order.

        Safe with bad input: a field that failed validation (for example a
        nonsense date) is simply ignored, the other fields still work, and the
        template shows the field's error.
        """
        self.is_valid()  # fills cleaned_data with the fields that passed
        data = self.cleaned_data
        return queryset.search(
            from_city=data.get("from_city", ""),
            to_city=data.get("to_city", ""),
            date=data.get("date"),
        ).sorted_by(data.get("sort"))
