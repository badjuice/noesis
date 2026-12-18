from datetime import datetime, timedelta
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from tickets.models import Ticket

from .models import Reminder
from .templatetags.reminders import due_choices, when


class Base(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("tech", password="x-pass-12345", display_name="Tech")
        self.client.force_login(self.user)
        self.ticket = Ticket.objects.create(number=3, title="Toner", req_name="X")

    def add(self, **kw):
        kw.setdefault("owner", self.user)
        kw.setdefault("due_at", timezone.now() + timedelta(hours=2))
        return Reminder.objects.create(**kw)


class ReminderTests(Base):
    def post(self, **data):
        data = {f"reminder-{k}" if k in ("text", "due_at") else k: v for k, v in data.items()}
        return self.client.post(reverse("reminder_list"), data)

    def test_create_and_back_to_ticket(self):
        r = self.post(text="Call supplier", due_at="2026-12-21T08:00", ticket="3", next="/tickets/3/#reminders")
        self.assertRedirects(r, "/tickets/3/#reminders", fetch_redirect_response=False)
        rem = Reminder.objects.get()
        self.assertEqual((rem.owner, rem.ticket, rem.text), (self.user, self.ticket, "Call supplier"))
        self.assertEqual(timezone.localtime(rem.due_at).strftime("%Y-%m-%d %H:%M"), "2026-12-21 08:00")

    def test_text_optional_only_with_a_ticket(self):
        self.post(due_at="2026-12-21T08:00", ticket="3", next="/")
        self.assertEqual(Reminder.objects.count(), 1)
        r = self.post(due_at="2026-12-21T08:00")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Reminder.objects.count(), 1)

    def test_unsafe_next_is_ignored(self):
        r = self.post(text="x", due_at="2026-12-21T08:00", next="https://evil.example/")
        self.assertRedirects(r, reverse("reminder_list"))

    def test_done_snooze_delete(self):
        rem = self.add(text="x", due_at=timezone.now() - timedelta(hours=1))
        self.assertTrue(rem.is_due)
        self.client.post(reverse("reminder_done", args=[rem.pk]))
        rem.refresh_from_db()
        self.assertIsNotNone(rem.done_at)
        self.client.post(reverse("reminder_snooze", args=[rem.pk]))
        rem.refresh_from_db()
        self.assertIsNone(rem.done_at)
        self.assertEqual(timezone.localtime(rem.due_at).date(), timezone.localdate() + timedelta(days=1))
        self.client.post(reverse("reminder_delete", args=[rem.pk]))
        self.assertFalse(Reminder.objects.exists())

    def test_others_reminders_stay_private(self):
        other = User.objects.create_user("other")
        theirs = self.add(owner=other, text="secret", due_at=timezone.now() - timedelta(hours=1))
        self.assertEqual(self.client.get(reverse("reminder_edit", args=[theirs.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("reminder_done", args=[theirs.pk])).status_code, 404)
        for url in (reverse("reminder_list"), reverse("dashboard")):
            self.assertNotContains(self.client.get(url), "secret")

    def test_due_count_in_sidebar_and_dashboard(self):
        self.add(text="Overdue thing", due_at=timezone.now() - timedelta(minutes=5))
        self.add(text="Later thing")
        page = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("Overdue thing", page)
        self.assertIn("Later thing", page)
        self.assertRegex(page, r'bg-primary px-1.5[^>]*>1<span class="sr-only">')

    def test_badge_only_on_reminders(self):
        # Pages with their own "count" (ticket list, knowledge base) must not put it on every sidebar item.
        self.add(text="x", due_at=timezone.now() - timedelta(minutes=5))
        for name in ("ticket_list", "article_list", "dashboard"):
            page = self.client.get(reverse(name)).content.decode()
            self.assertEqual(page.count('bg-primary px-1.5'), 1, name)

    def test_quick_choices(self):
        thursday = timezone.make_aware(datetime(2026, 12, 17, 15, 40))
        values = [v.strftime("%a %d %H:%M") for _label, v in due_choices(thursday)]
        self.assertEqual(values, ["Thu 17 16:40", "Fri 18 08:00", "Mon 21 08:00", "Thu 24 08:00"])

    def test_when(self):
        now = timezone.localtime()
        with mock.patch("django.utils.translation.gettext", lambda s: s):
            self.assertIn(now.strftime("%H:%M"), when(now))


class TicketPageTests(Base):
    def test_ticket_reminders_and_mentions(self):
        from contacts.models import Collaborator
        from knowledge.models import Article
        from tickets.models import WorkLogEntry

        self.add(ticket=self.ticket, text="Check toner arrived")
        other = Ticket.objects.create(number=4, title="Other", req_name="Y", description="Same as #T-0003.")
        WorkLogEntry.objects.create(ticket=other, text="See #T-0003")
        Ticket.objects.create(number=30, title="Not me", req_name="Z", description="#T-0030 and #T-00031")
        Article.objects.create(title="Toner guide", body="Example: #T-0003")
        Collaborator.objects.create(name="Ana", notes="Asked about #T-3, not a mention")
        page = self.client.get(reverse("ticket_detail", args=[3])).content.decode()
        self.assertIn("Check toner arrived", page)
        self.assertIn("Toner guide", page)
        self.assertEqual(page.count('href="/tickets/4/"'), 1)  # one entry per ticket
        self.assertNotIn('href="/tickets/30/"', page)
        self.assertNotIn("Ana", page)
