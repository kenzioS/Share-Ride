"""Form used by drivers to create and edit a trip."""
from django import forms
from django.utils import timezone

from rides.models import Trip

DATETIME_LOCAL = "%Y-%m-%dT%H:%M"  # the format of <input type="datetime-local">


class TripForm(forms.ModelForm):
    """ENCAPSULATION: every rule about a valid trip input lives in this one class.

    The form does NOT ask for the driver. The view sets it from request.user, so
    nobody can publish a trip in someone else's name by editing the page.
    The rule "two different cities" is not repeated here: Trip.clean() already
    has it and a ModelForm calls it automatically.
    """

    departure = forms.DateTimeField(
        input_formats=[DATETIME_LOCAL, "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_LOCAL),
        help_text="Date and time the trip starts",
    )

    class Meta:
        model = Trip
        fields = ["from_city", "to_city", "departure", "price_per_seat", "total_seats"]
        widgets = {
            "total_seats": forms.NumberInput(attrs={"min": 1, "max": 8}),
            "price_per_seat": forms.NumberInput(attrs={"min": 0.01, "step": "0.01"}),
        }

    def __init__(self, *args, ask_car_brand=True, **kwargs):
        super().__init__(*args, **kwargs)
        if ask_car_brand:
            self.fields["car_brand"] = forms.CharField(
                label="Car brand",
                max_length=50,
                help_text="Saved to your account and used for your rides.",
                widget=forms.TextInput(attrs={"placeholder": "Toyota Camry"}),
            )
            self.order_fields(
                [
                    "from_city",
                    "to_city",
                    "car_brand",
                    "departure",
                    "price_per_seat",
                    "total_seats",
                ]
            )
        else:
            self.fields.pop("car_brand", None)

    def clean_from_city(self):
        return self.cleaned_data["from_city"].strip()

    def clean_to_city(self):
        return self.cleaned_data["to_city"].strip()

    def clean_car_brand(self):
        return (self.cleaned_data.get("car_brand") or "").strip()

    def clean_departure(self):
        departure = self.cleaned_data["departure"]
        # When editing, a trip may keep its old time; only a CHANGED time must be in the future.
        # The browser sends minutes only, so compare without seconds.
        if self.instance.pk and departure == self.instance.departure.replace(second=0, microsecond=0):
            return self.instance.departure
        if departure <= timezone.now():
            raise forms.ValidationError("Departure must be in the future.")
        return departure

    def clean_total_seats(self):
        seats = self.cleaned_data["total_seats"]
        if self.instance.pk and seats < self.instance.booked_seats:
            raise forms.ValidationError(
                f"{self.instance.booked_seats} seat(s) are already booked, "
                "so you cannot offer fewer than that."
            )
        return seats
