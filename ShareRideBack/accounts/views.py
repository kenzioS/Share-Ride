from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from rides.models import Booking, Review, Trip

from .forms import ProfileForm, RegisterForm
from .models import User


def register(request):
    preset_role = request.GET.get("role") or request.POST.get("role")
    if preset_role not in (User.Role.DRIVER, User.Role.PASSENGER):
        preset_role = User.Role.PASSENGER

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = preset_role
            user.save()
            login(request, user)
            if user.is_driver:
                return redirect("trip_create")
            return redirect("trip_list")
    else:
        form = RegisterForm()

    return render(
        request,
        "registration/register.html",
        {"form": form, "preset_role": preset_role},
    )


@login_required
@require_POST
def set_role(request):
    role = request.POST.get("role")
    if role not in (User.Role.DRIVER, User.Role.PASSENGER):
        messages.error(request, "Invalid role.")
        return redirect("home")

    request.user.role = role
    request.user.save(update_fields=["role"])

    if role == User.Role.DRIVER:
        messages.success(request, "You are in driver mode.")
        return redirect("trip_create")

    messages.success(request, "You are in passenger mode.")
    return redirect("trip_list")


@login_required
def profile(request):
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
    user = request.user
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=user)
        if form.is_valid():
            previous_brand = user.car_brand
            form.save()
            if user.is_driver and user.car_brand and user.car_brand != previous_brand:
                Trip.objects.filter(driver=user).update(car_brand=user.car_brand)
            messages.success(request, "Your profile was updated.")
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect("accounts:profile")
    else:
        form = ProfileForm(instance=user)
    return render(request, "profile_edit.html", {"form": form, "next": next_url})