from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from rides.querysets import BookingQuerySet, ReviewQuerySet, TripQuerySet


class TimeStampedModel(models.Model):

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

class Trip(TimeStampedModel):

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CANCELLED = "cancelled", "Cancelled"

    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="trips"
    )
    from_city = models.CharField(max_length=100)
    to_city = models.CharField(max_length=100)
    car_brand = models.CharField("Car brand", max_length=50)
    departure = models.DateTimeField(help_text="Date and time the trip starts")
    price_per_seat = models.DecimalField(
        "Price per seat (KGS)", max_digits=8, decimal_places=2, validators=[MinValueValidator(0.01)]
    )
    total_seats = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(8)]
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)

    objects = TripQuerySet.as_manager()  # adds with_rating(), search(), sorted_by()

    class Meta:
        ordering = ["departure"]
        constraints = [
            # Safety net inside the database: even a bug in our Python code cannot save nonsense.
            models.CheckConstraint(condition=models.Q(total_seats__gte=1), name="trip_has_at_least_one_seat"),
            models.CheckConstraint(condition=models.Q(price_per_seat__gt=0), name="trip_price_is_positive"),
        ]

    @property
    def route(self) -> str:
        return f"{self.from_city} → {self.to_city}"

    @property
    def is_past(self) -> bool:
        return self.departure < timezone.now()

    @property
    def is_cancelled(self) -> bool:
        return self.status == self.Status.CANCELLED

    @property
    def booked_seats(self) -> int:
        """Seats taken by CONFIRMED bookings (a cancelled booking gives its seats back)."""
        annotated = getattr(self, "booked_seats_annotated", None)  # filled in by Trip.objects.with_seats()
        if annotated is not None:
            return annotated  # list pages: already loaded together with the trip, no extra query
        total = self.bookings.filter(status=Booking.Status.CONFIRMED).aggregate(total=models.Sum("seats"))["total"]
        return total or 0

    @property
    def free_seats(self) -> int:
        # Calculated every time, never stored: a stored number could drift out of sync.
        return self.total_seats - self.booked_seats

    @property
    def is_full(self) -> bool:
        return self.free_seats <= 0

    @property
    def is_bookable(self) -> bool:
        """Open, not departed and not full: a passenger may still take a seat."""
        return not self.is_cancelled and not self.is_past and not self.is_full

    @property
    def occupancy_percent(self) -> int:
        """How full the trip is (0-100). Used by the progress bar on My trips."""
        if not self.total_seats:
            return 0
        return round(100 * self.booked_seats / self.total_seats)

    def clean(self):
        """Model-level validation. Forms and the admin call this automatically."""
        if self.from_city and self.to_city and self.from_city.strip().lower() == self.to_city.strip().lower():
            raise ValidationError({"to_city": "Destination must be different from the departure city."})

    def __str__(self) -> str:
        return f"{self.route} ({self.departure:%d %b %Y %H:%M})"



class Booking(TimeStampedModel):
    """A passenger's reservation of seats on a trip.

    Booking is the link between Passenger and Trip: one passenger can book many trips,
    and one trip can have many passengers (a many-to-many relationship with its own data).
    """

    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="bookings")
    passenger = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings"
    )
    seats = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    total_price = models.DecimalField(max_digits=10, decimal_places=2)  # price locked at booking time
    pricing_plan = models.CharField(max_length=50, default="Standard price")  # which tariff was used
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CONFIRMED)

    objects = BookingQuerySet.as_manager()  # adds for_list()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["trip", "passenger"],
                condition=models.Q(status="confirmed"),
                name="one_active_booking_per_passenger_per_trip",
            ),
            models.CheckConstraint(condition=models.Q(seats__gte=1), name="booking_has_at_least_one_seat"),
        ]

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.CONFIRMED

    @property
    def has_review(self) -> bool:
        return hasattr(self, "review")  # a reverse one-to-one raises when there is no review

    @property
    def can_be_reviewed(self) -> bool:
        """Confirmed booking, the trip has departed, and no review yet."""
        return self.is_active and self.trip.is_past and not self.has_review

    def __str__(self) -> str:
        return f"{self.passenger} - {self.trip.route} ({self.seats} seat(s))"



class Review(TimeStampedModel):
    """A passenger's rating of the driver, tied to ONE booking, so one review per ride."""

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="review")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)

    objects = ReviewQuerySet.as_manager()  # adds for_driver() and latest_for_driver()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5), name="review_rating_between_1_and_5"
            ),
        ]

    @property
    def passenger(self):
        return self.booking.passenger

    @property
    def driver(self):
        return self.booking.trip.driver

    def __str__(self) -> str:
        return f"{self.rating}/5 for booking #{self.booking_id}"


class Notification(TimeStampedModel):
    """An in-app message shown to one user as a popup on the site."""

    class Kind(models.TextChoices):
        INFO = "info", "Info"
        SUCCESS = "success", "Success"
        WARNING = "warning", "Warning"
        DANGER = "danger", "Danger"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    subject = models.CharField(max_length=200)
    message = models.TextField()
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.INFO)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.recipient}: {self.subject}"
