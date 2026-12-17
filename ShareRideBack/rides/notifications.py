"""Notifications: who tells the users that something happened, and how.

ABSTRACTION:  `Notifier` is an abstract base class. The rest of the app talks to
              this interface only (`notifier.booking_made(booking)`) and knows
              nothing about consoles or e-mail.
POLYMORPHISM: every subclass implements the same method, `send(...)`, but each
              one delivers the message differently:
                  ConsoleNotifier  -> prints it (demo / development)
                  EmailNotifier    -> sends an e-mail
                  NullNotifier     -> does nothing (used by the test run)
INHERITANCE:  `booking_made` and `trip_cancelled` are written ONCE in the base
              class (they decide WHAT to say) and are inherited by all of them.
              A subclass only decides HOW to deliver.
The active notifier is chosen by the NOTIFIER setting, so a new way of
notifying (SMS, Telegram...) needs one new class and no change in the views
or services.
"""
import logging
from abc import ABC, abstractmethod

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class Notifier(ABC):
    """Common interface of every notifier."""

    @abstractmethod
    def send(self, recipient, subject: str, message: str) -> None:
        """Deliver one message to one user. Each subclass decides how."""

    # --- what to say (shared by all notifiers) -------------------------------

    def booking_made(self, booking) -> None:
        """Tell the driver about a new booking and confirm it to the passenger."""
        trip = booking.trip
        when = self._when(trip)
        route = f"{trip.from_city} to {trip.to_city}"
        self.send(
            trip.driver,
            f"New booking: {route}",
            f"{booking.passenger.username} booked {booking.seats} seat(s) "
            f"on your trip {route} ({when}).",
        )
        self.send(
            booking.passenger,
            f"Booking confirmed: {route}",
            f"You booked {booking.seats} seat(s) on {route} ({when}). "
            f"Total price: {booking.total_price:.0f} KGS.",
        )

    def trip_cancelled(self, trip, passengers) -> None:
        """Tell every passenger that the driver cancelled the trip."""
        route = f"{trip.from_city} to {trip.to_city}"
        for passenger in passengers:
            self.send(
                passenger,
                f"Trip cancelled: {route}",
                f"The driver cancelled the trip {route} ({self._when(trip)}). "
                "Your booking was cancelled too.",
            )

    @staticmethod
    def _when(trip) -> str:
        return timezone.localtime(trip.departure).strftime("%d %b %Y, %H:%M")


class ConsoleNotifier(Notifier):
    """Prints the message in the terminal where the server runs."""

    def send(self, recipient, subject: str, message: str) -> None:
        print(f"[notification] to {recipient.username}: {subject} - {message}")


class EmailNotifier(Notifier):
    """Sends the message as an e-mail (EMAIL_BACKEND decides where it really goes)."""

    def send(self, recipient, subject: str, message: str) -> None:
        if not recipient.email:
            logger.info("No e-mail address for %s, message skipped.", recipient.username)
            return
        send_mail(subject, message, None, [recipient.email])


class NullNotifier(Notifier):
    """Does nothing. Used while running the tests so they stay quiet."""

    def send(self, recipient, subject: str, message: str) -> None:
        return None


def get_notifier() -> Notifier:
    """Build the notifier named in settings.NOTIFIER (a dotted path to a class)."""
    path = getattr(settings, "NOTIFIER", "rides.notifications.ConsoleNotifier")
    return import_string(path)()


def create_trip_cancelled_notifications(trip, passengers) -> None:
    """Store an in-app popup notification for every passenger of a cancelled trip."""
    from rides.models import Notification  # local import avoids an app-loading cycle

    route = f"{trip.from_city} to {trip.to_city}"
    subject = f"Trip cancelled: {route}"
    message = (
        f"The driver cancelled the trip {route} ({Notifier._when(trip)}). "
        "Your booking was cancelled too."
    )
    Notification.objects.bulk_create(
        [
            Notification(
                recipient=passenger,
                subject=subject,
                message=message,
                kind=Notification.Kind.WARNING,
            )
            for passenger in passengers
        ]
    )


def notify_safely(method_name: str, *args) -> None:
    """Call a Notifier method, but never let a notification problem break the real action.

    A booking that was saved must stay saved even if the e-mail server is down.
    """
    try:
        getattr(get_notifier(), method_name)(*args)
    except Exception:  # noqa: BLE001 - deliberately broad, see docstring
        logger.exception("Notification '%s' failed.", method_name)
