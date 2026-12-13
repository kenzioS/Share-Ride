"""The two review templates, tested on their own (with a stand-in base.html and URL table)."""
from datetime import timedelta
from pathlib import Path

from django import forms
from django.conf import settings
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from rides.models import Review

from .helpers import make_booking, make_trip, make_user

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [Path(settings.BASE_DIR) / "templates"],
        "OPTIONS": {
            "loaders": [
                ("django.template.loaders.locmem.Loader",
                 {"base.html": "<html>{% block title %}{% endblock %}|{% block content %}{% endblock %}</html>"}),
                "django.template.loaders.filesystem.Loader",
            ],
            "context_processors": ["django.template.context_processors.request"],
        },
    }
]


class ReviewTemplateForm(forms.Form):  # stands in for BE2's real form
    rating = forms.IntegerField(min_value=1, max_value=5, label="Rating")
    comment = forms.CharField(required=False, label="Comment")


@override_settings(TEMPLATES=TEMPLATES, ROOT_URLCONF="tests.stub_urls")
class ReviewTemplateTests(TestCase):
    def setUp(self):
        self.driver = make_user()
        self.anna = make_user("anna", role=User.Role.PASSENGER)
        self.past = make_trip(self.driver, from_city="Bishkek", to_city="Karakol",
                              departure=timezone.now() - timedelta(days=1))
        self.booking = make_booking(self.past, self.anna)

    def partial(self, reviews):
        return render_to_string("rides/_latest_reviews.html", {"trip": self.past, "latest_reviews": reviews})

    def test_latest_reviews_show_stars_reviewer_and_comment(self):
        Review.objects.create(booking=self.booking, rating=4, comment="Smooth ride")
        out = self.partial(Review.objects.latest_for_driver(self.driver))
        for text in ("Reviews of driver1", "★ 4", "anna", "Smooth ride"):
            self.assertIn(text, out)

    def test_a_driver_without_reviews_shows_a_friendly_message(self):
        self.assertIn("No reviews yet", self.partial([]))

    def test_review_text_cannot_inject_html(self):
        Review.objects.create(booking=self.booking, rating=1, comment="<script>alert(1)</script>")
        out = self.partial(Review.objects.latest_for_driver(self.driver))
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)

    def test_review_form_page_shows_the_trip_and_the_form_fields(self):
        out = render_to_string("bookings/review_form.html", {"form": ReviewTemplateForm(), "booking": self.booking})
        for text in ("Rate your driver", "Bishkek", "Karakol", "driver1", "Rating", "Comment", 'method="post"', "/my-bookings/"):
            self.assertIn(text, out)

    def test_review_form_page_shows_validation_errors_next_to_the_fields(self):
        form = ReviewTemplateForm(data={"rating": "9"})
        self.assertFalse(form.is_valid())
        out = render_to_string("bookings/review_form.html", {"form": form, "booking": self.booking})
        self.assertIn("has-error", out)
        self.assertIn("less than or equal to 5", out)
