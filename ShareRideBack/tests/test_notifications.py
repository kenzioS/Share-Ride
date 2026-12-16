import io
from contextlib import redirect_stdout

from django.core import mail
from django.test import TestCase, override_settings

from accounts.models import User
from rides.models import Booking
from rides.notifications import (
    ConsoleNotifier,
    EmailNotifier,
    Notifier,
    NullNotifier,
    get_notifier,
    notify_safely,
)
from rides.trip_service import TripService
from tests.helpers import make_booking, make_trip, make_user


class RecordingNotifier(Notifier):
    """A test double: remembers every message instead of sending it."""

    sent = []

    def send(self, recipient, subject, message):
        RecordingNotifier.sent.append((recipient, subject, message))


class BrokenNotifier(Notifier):
    def send(self, recipient, subject, message):
        raise RuntimeError("mail server is down")


RECORDING = "tests.test_notifications.RecordingNotifier"
BROKEN = "tests.test_notifications.BrokenNotifier"


class NotifierBaseTests(TestCase):
    def setUp(self):
        RecordingNotifier.sent = []
        self.driver = make_user("driver1", email="driver@example.com")
        self.passenger = make_user("pass1", role=User.Role.PASSENGER, email="pass@example.com")
        self.trip = make_trip(self.driver)

    def test_abstract_class_cannot_be_created(self):
        with self.assertRaises(TypeError):
            Notifier()

    def test_subclass_without_send_cannot_be_created(self):
        class Incomplete(Notifier):
            pass

        with self.assertRaises(TypeError):
            Incomplete()

    def test_all_notifiers_share_the_interface(self):
        for cls in (ConsoleNotifier, EmailNotifier, NullNotifier):
            self.assertTrue(issubclass(cls, Notifier))

    def test_booking_made_messages_driver_and_passenger(self):
        booking = make_booking(self.trip, self.passenger, seats=2)
        RecordingNotifier.sent = []
        RecordingNotifier().booking_made(booking)
        recipients = [r for r, _s, _m in RecordingNotifier.sent]
        self.assertEqual(recipients, [self.driver, self.passenger])
        self.assertIn("pass1 booked 2 seat(s)", RecordingNotifier.sent[0][2])

    def test_trip_cancelled_messages_each_passenger(self):
        RecordingNotifier().trip_cancelled(self.trip, [self.passenger, self.driver])
        self.assertEqual(len(RecordingNotifier.sent), 2)
        self.assertIn("Trip cancelled", RecordingNotifier.sent[0][1])


class DeliveryTests(TestCase):
    """POLYMORPHISM: the same send() call behaves differently in each class."""

    def setUp(self):
        self.user = make_user("anna", email="anna@example.com")

    def test_console_prints(self):
        out = io.StringIO()
        with redirect_stdout(out):
            ConsoleNotifier().send(self.user, "Hello", "Body text")
        self.assertIn("to anna: Hello - Body text", out.getvalue())

    def test_email_sends_mail(self):
        EmailNotifier().send(self.user, "Hello", "Body text")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["anna@example.com"])
        self.assertEqual(mail.outbox[0].subject, "Hello")

    def test_email_skips_user_without_address(self):
        EmailNotifier().send(make_user("noemail", email=""), "Hello", "Body")
        self.assertEqual(mail.outbox, [])

    def test_null_does_nothing(self):
        out = io.StringIO()
        with redirect_stdout(out):
            NullNotifier().send(self.user, "Hello", "Body")
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(mail.outbox, [])


class ChoosingNotifierTests(TestCase):
    def test_tests_run_with_the_quiet_notifier(self):
        self.assertIsInstance(get_notifier(), NullNotifier)

    @override_settings(NOTIFIER="rides.notifications.EmailNotifier")
    def test_setting_chooses_the_class(self):
        self.assertIsInstance(get_notifier(), EmailNotifier)


@override_settings(NOTIFIER=RECORDING)
class AutomaticNotificationTests(TestCase):
    def setUp(self):
        RecordingNotifier.sent = []
        self.driver = make_user("driver1")
        self.p1 = make_user("p1", role=User.Role.PASSENGER)
        self.trip = make_trip(self.driver)

    def test_new_booking_notifies_driver_and_passenger(self):
        make_booking(self.trip, self.p1)
        self.assertEqual([r for r, _s, _m in RecordingNotifier.sent], [self.driver, self.p1])

    def test_changing_a_booking_does_not_notify_again(self):
        booking = make_booking(self.trip, self.p1)
        RecordingNotifier.sent = []
        booking.status = Booking.Status.CANCELLED
        booking.save()
        self.assertEqual(RecordingNotifier.sent, [])

    def test_cancelling_a_trip_notifies_its_passengers_only(self):
        make_booking(self.trip, self.p1)
        p2 = make_user("p2", role=User.Role.PASSENGER)
        make_booking(self.trip, p2, status=Booking.Status.CANCELLED)
        RecordingNotifier.sent = []
        TripService.cancel(trip=self.trip, driver=self.driver)
        self.assertEqual([r for r, _s, _m in RecordingNotifier.sent], [self.p1])

    @override_settings(NOTIFIER=BROKEN)
    def test_failing_notifier_does_not_break_the_booking(self):
        with self.assertLogs("rides.notifications", level="ERROR"):
            booking = make_booking(self.trip, self.p1)
        self.assertTrue(Booking.objects.filter(pk=booking.pk).exists())

    @override_settings(NOTIFIER=BROKEN)
    def test_failing_notifier_does_not_break_trip_cancel(self):
        with override_settings(NOTIFIER=RECORDING):
            make_booking(self.trip, self.p1)
        with self.assertLogs("rides.notifications", level="ERROR"):
            TripService.cancel(trip=self.trip, driver=self.driver)
        self.trip.refresh_from_db()
        self.assertTrue(self.trip.is_cancelled)

    def test_notify_safely_swallows_errors(self):
        with override_settings(NOTIFIER=BROKEN), self.assertLogs("rides.notifications", level="ERROR"):
            notify_safely("trip_cancelled", self.trip, [self.p1])
