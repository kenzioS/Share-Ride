"""Hooks that fire when data changes.

A new Booking triggers a notification no matter WHERE it was created (the
website, the JSON API, the admin or the demo seed), so no view has to remember it.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver

from rides.models import Booking
from rides.notifications import notify_safely


@receiver(post_save, sender=Booking)
def notify_on_new_booking(sender, instance, created, **kwargs):
    if created:
        notify_safely("booking_made", instance)
