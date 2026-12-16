"""Driver ranking page: drivers ordered by the average rating they got from passengers."""
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count
from django.views.generic import ListView


class DriverRankingView(ListView):
    """Public page. Only drivers with at least one review are ranked."""

    template_name = "driver_ranking.html"
    context_object_name = "drivers"

    def get_queryset(self):
        User = get_user_model()
        return (
            User.objects.filter(role=User.Role.DRIVER)
            .annotate(
                rating=Avg("trips__bookings__review__rating"),
                review_count=Count("trips__bookings__review", distinct=True),
                ride_count=Count("trips", distinct=True),
            )
            .filter(review_count__gt=0)
            .order_by("-rating", "-review_count", "username")
        )
