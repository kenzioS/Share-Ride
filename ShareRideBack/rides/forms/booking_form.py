"""Forms that validate passenger input before the services enforce the rules."""
from django import forms


class BookingForm(forms.Form):
    """How many seats does the passenger want?

    The trip and the passenger are NOT form fields: the view takes the trip from
    the URL and the passenger from request.user, so they cannot be forged.
    """

    seats = forms.IntegerField(
        min_value=1,
        initial=1,
        widget=forms.NumberInput(attrs={"min": 1}),
    )


class ReviewForm(forms.Form):
    """A rating (1-5 stars) and an optional comment for one completed ride."""

    rating = forms.IntegerField(min_value=1, max_value=5)
    comment = forms.CharField(required=False, max_length=2000, widget=forms.Textarea)

    def clean_comment(self):
        return self.cleaned_data["comment"].strip()
