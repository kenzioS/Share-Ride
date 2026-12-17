from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """A Share-Ride account.

    INHERITANCE: AbstractUser already gives us username, password (hashed), email,
    first/last name, is_staff, ... We only add what our app needs: a role and a phone.
    """

    class Role(models.TextChoices):
        DRIVER = "driver", "Driver"
        PASSENGER = "passenger", "Passenger"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.PASSENGER)
    phone = models.CharField(max_length=20, blank=True)
    car_brand = models.CharField("Car brand", max_length=50, blank=True, default="")

    # ENCAPSULATION: callers ask user.is_driver instead of comparing role strings.
    @property
    def is_driver(self) -> bool:
        return self.role == self.Role.DRIVER

    @property
    def is_passenger(self) -> bool:
        return self.role == self.Role.PASSENGER

    def __str__(self) -> str:
        return self.get_full_name() or self.username
