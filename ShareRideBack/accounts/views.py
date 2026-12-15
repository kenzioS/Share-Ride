from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count
from django.shortcuts import redirect, render

from rides.models import Booking, Review, Trip

from .forms import ProfileForm, RegisterForm


def register(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("/")
    else:
        form = RegisterForm()
    return render(request, "registration/register.html", {"form": form})


@login_required
def profile(request):
    #Show the current user's profile, stats and recent activity.
    user = request.user
    context = {
        "profile_user": user,
        "role_label": user.get_role_display(),
    }

    if user.is_driver:
        trips = Trip.objects.filter(driver=user)
        context["trips_count"] = trips.count()
        context["open_trips_count"] = trips.filter(status=Trip.Status.OPEN).count()
        rating = Review.objects.for_driver(user).aggregate(
            avg=Avg("rating"),
            count=Count("id"),
        )
        context["driver_rating"] = rating["avg"]
        context["driver_review_count"] = rating["count"] or 0
        context["recent_trips"] = list(
            trips.select_related("driver").order_by("-departure")[:5]
        )
        context["latest_reviews"] = list(
            Review.objects.latest_for_driver(user, limit=5)
        )
    else:
        bookings = Booking.objects.filter(passenger=user)
        context["bookings_count"] = bookings.count()
        context["confirmed_bookings_count"] = bookings.filter(
            status=Booking.Status.CONFIRMED
        ).count()
        context["recent_bookings"] = list(
            bookings.select_related("trip", "trip__driver").order_by(
                "-trip__departure"
            )[:5]
        )

    return render(request, "profile.html", context)


@login_required
def profile_edit(request):
    #Edit name, email and phone. Role cannot be changed here.
    user = request.user
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile was updated.")
            return redirect("accounts:profile")
    else:
        form = ProfileForm(instance=user)
    return render(request, "profile_edit.html", {"form": form})