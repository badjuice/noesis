"""Reminders (SPEC §3): a note to yourself for a given time, optionally about a ticket. Each person sees only their own."""
from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class ReminderQuerySet(models.QuerySet):
    def pending(self):
        return self.filter(done_at__isnull=True)

    def due(self):
        return self.pending().filter(due_at__lte=timezone.now())


class Reminder(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reminders")
    text = models.TextField(_("reminder"), blank=True)
    due_at = models.DateTimeField(_("when"))
    ticket = models.ForeignKey("tickets.Ticket", null=True, blank=True, on_delete=models.CASCADE, related_name="reminders")
    done_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    objects = ReminderQuerySet.as_manager()

    class Meta:
        ordering = ["due_at", "pk"]

    def __str__(self):
        return self.text[:60] or str(self.ticket)

    def get_absolute_url(self):
        return reverse("reminder_edit", args=[self.pk])

    @property
    def is_due(self):
        return self.done_at is None and self.due_at <= timezone.now()
