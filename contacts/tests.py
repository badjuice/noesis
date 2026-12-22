from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import Collaborator


class PickerTests(TestCase):
    """The list under the ticket form's requester search."""

    def setUp(self):
        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))

    def pick(self, q=""):
        return self.client.get(reverse("contact_picker"), {"q": q})

    def test_lists_contacts_before_typing(self):
        Collaborator.objects.create(name="Marta Silva")
        Collaborator.objects.create(name="Antigo", archived=True)
        r = self.pick()
        self.assertContains(r, "Marta Silva")
        self.assertNotContains(r, "Antigo")

    def test_typing_narrows_the_list(self):
        Collaborator.objects.create(name="Marta Silva", department="Finanças")
        Collaborator.objects.create(name="Pedro Gomes")
        r = self.pick("finan")
        self.assertContains(r, "Marta Silva")
        self.assertNotContains(r, "Pedro Gomes")

    def test_nothing_shown_without_contacts(self):
        self.assertNotContains(self.pick(), "<ul")
        self.assertContains(self.pick("x"), "<ul")  # says that nothing matches


class PhoneTests(TestCase):
    def test_shown_with_country_code_and_spaces(self):
        from common import phones
        self.assertEqual(phones.display("9912345"), "(+238) 991 23 45")
        self.assertEqual(phones.display("+238 991 23 45"), "(+238) 991 23 45")
        self.assertEqual(phones.display("002389912345"), "(+238) 991 23 45")
        self.assertEqual(phones.display("4099"), "4099")
        self.assertEqual(phones.display("+351 912 345 678"), "+351 912 345 678")
        self.assertEqual(phones.tel_uri("991 23 45"), "tel:+2389912345")
        self.assertEqual(phones.tel_uri("4099"), "tel:4099")

    def test_direct_line_is_filed_as_the_extension(self):
        c = Collaborator.objects.create(name="Rui")
        p = c.phones.create(kind="institutional", number="333 40 98")
        self.assertEqual((p.number, p.kind), ("4098", "extension"))
        other = c.phones.create(kind="institutional", number="3335015")  # not an extension: kept
        self.assertEqual((other.number, other.kind), ("3335015", "institutional"))

    def test_new_numbers_get_a_likely_type(self):
        from common import phones
        self.assertEqual([phones.guess_kind(n) for n in ("4012", "3334012", "5987654", "2601234")],
                         ["extension", "extension", "mobile", "institutional"])


class CorrectionFormTests(TestCase):
    def setUp(self):
        from accounts.models import User
        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))

    def test_rename_corrects_closed_tickets_only_when_asked(self):
        from django.utils import timezone
        from tickets.models import Ticket
        c = Collaborator.objects.create(name="Ana")
        t = Ticket.objects.create(number=1, title="T", category="fault", opened_at=timezone.now(), requester=c,
                                  req_name="Ana", status="solved", closed_at=timezone.now())
        data = {"name": "Ana Rita", "phones-TOTAL_FORMS": "0", "phones-INITIAL_FORMS": "0",
                "emails-TOTAL_FORMS": "0", "emails-INITIAL_FORMS": "0"}
        url = reverse("contact_edit", args=[c.pk])
        self.assertContains(self.client.get(url), 'name="fix_closed"')
        self.client.post(url, data)
        t.refresh_from_db()
        self.assertEqual(t.req_name, "Ana")
        self.client.post(url, {**data, "fix_closed": "on"})
        t.refresh_from_db()
        self.assertEqual(t.req_name, "Ana Rita")

    def test_pages_are_not_kept_by_the_browser(self):
        r = self.client.get(reverse("contact_list"))
        self.assertIn("no-store", r["Cache-Control"])
