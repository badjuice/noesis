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


class PrimaryPickTests(TestCase):
    """The primary phone or e-mail is picked with a radio button; rows are removed with a button."""

    def setUp(self):
        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))
        self.c = Collaborator.objects.create(name="Ana")
        self.a = self.c.emails.create(kind="institutional", address="ana@example.com", primary=True)
        self.b = self.c.emails.create(kind="personal", address="ana.p@example.com")

    def post(self, **extra):
        data = {"name": "Ana", "phones-TOTAL_FORMS": "0", "phones-INITIAL_FORMS": "0",
                "emails-TOTAL_FORMS": "2", "emails-INITIAL_FORMS": "2",
                "emails-0-id": self.a.pk, "emails-0-kind": "institutional", "emails-0-address": "ana@example.com",
                "emails-1-id": self.b.pk, "emails-1-kind": "personal", "emails-1-address": "ana.p@example.com", **extra}
        return self.client.post(reverse("contact_edit", args=[self.c.pk]), data)

    def test_the_form_shows_radios_and_a_remove_button(self):
        page = self.client.get(reverse("contact_edit", args=[self.c.pk]))
        self.assertContains(page, 'type="radio" name="emails-primary-pick" value="emails-0" checked')
        self.assertContains(page, "data-row-remove")
        self.assertNotContains(page, 'name="emails-0-primary"')

    def test_the_picked_row_becomes_the_only_primary(self):
        self.assertEqual(self.post(**{"emails-primary-pick": "emails-1"}).status_code, 302)
        self.assertEqual(list(self.c.emails.filter(primary=True).values_list("address", flat=True)), ["ana.p@example.com"])

    def test_remove(self):
        self.post(**{"emails-primary-pick": "emails-1", "emails-0-DELETE": "on"})
        self.assertEqual(list(self.c.emails.values_list("address", flat=True)), ["ana.p@example.com"])


class ContactPageTests(TestCase):
    def test_copy_buttons_and_a_clear_way_back(self):
        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))
        c = Collaborator.objects.create(name="Ana")
        c.phones.create(kind="mobile", number="9912345", primary=True)
        c.emails.create(kind="institutional", address="ana@example.com", primary=True)
        page = self.client.get(reverse("contact_detail", args=[c.pk]))
        self.assertContains(page, 'data-copy="(+238) 991 23 45"')
        self.assertContains(page, 'data-copy="ana@example.com"')
        self.assertContains(page, "Voltar aos Contactos")
        self.assertContains(self.client.get(reverse("contact_list")), 'data-copy="ana@example.com"')



class PhonePrefixTests(TestCase):
    def setUp(self):
        from accounts.models import User

        self.user = User.objects.create_user("tech", password="x-pass-12345", phone_prefix="333")
        self.client.force_login(self.user)
        self.c = Collaborator.objects.create(name="Ana", phone_prefix="333")
        self.c.phones.create(kind="extension", number="4099", primary=True)

    def test_helpers(self):
        from common import phones

        self.assertEqual(phones.display("4099", "333"), "4099")  # hidden unless the technician shows it
        token = phones.SHOW_PREFIX.set(True)
        try:
            self.assertEqual(phones.display("4099", "333"), "333 40 99")
            self.assertEqual(phones.display("4099", ""), "4099")
            self.assertEqual(phones.display("9912345", "333"), "(+238) 991 23 45")
        finally:
            phones.SHOW_PREFIX.reset(token)
        self.assertEqual(phones.tel_uri("4099", "333"), "tel:+2383334099")
        self.assertEqual(phones.tel_uri("4099", ""), "tel:4099")
        self.assertEqual(phones.extension("2614099", "261"), "4099")

    def test_the_preference_shows_or_hides_the_prefix(self):
        self.assertNotContains(self.client.get("/contacts/"), ">333 40 99</a>")
        self.user.show_phone_prefix = True
        self.user.save()
        page = self.client.get("/contacts/")
        self.assertContains(page, ">333 40 99</a>")
        self.assertContains(page, "tel:+2383334099")
        self.assertContains(self.client.get(f"/contacts/{self.c.pk}/"), ">333 40 99</a>")

    def test_the_copy_button_copies_the_whole_line(self):
        from common import phones

        self.assertEqual(phones.copy_text("4099", "333"), "333 40 99")
        self.assertEqual(phones.copy_text("4099", ""), "4099")
        self.assertEqual(phones.copy_text("9912345", "333"), "(+238) 991 23 45")
        for url in ("/contacts/", f"/contacts/{self.c.pk}/", "/contacts/?view=cards"):
            self.assertContains(self.client.get(url), 'data-copy="333 40 99"')

    def test_new_contacts_get_the_default_prefix(self):
        self.assertContains(self.client.get("/contacts/new/"), 'value="333"')
        self.user.phone_prefix = ""
        self.user.save()
        self.assertNotContains(self.client.get("/contacts/new/"), 'name="phone_prefix" value="333"')

    def test_a_direct_line_is_filed_with_the_contacts_own_prefix(self):
        c = Collaborator.objects.create(name="Rui", phone_prefix="261")
        p = c.phones.create(kind="institutional", number="2614012")
        self.assertEqual((p.number, p.kind), ("4012", "extension"))

    def test_the_prefix_is_digits(self):
        from contacts.forms import CollaboratorForm

        self.assertFalse(CollaboratorForm({"name": "Inês", "phone_prefix": "33a"}).is_valid())
        form = CollaboratorForm({"name": "Inês", "phone_prefix": " 3 33 "})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["phone_prefix"], "333")

    def test_preferences_save_both(self):
        page = self.client.get("/preferences/")
        self.assertContains(page, 'name="phone_prefix"')
        self.assertContains(page, 'name="show_phone_prefix"')


class CountryCodeTests(TestCase):
    """With the prefix shown, the country code can go in front of extensions too."""

    def setUp(self):
        from accounts.models import User

        self.user = User.objects.create_user("tech", password="x-pass-12345", show_phone_prefix=True)
        self.client.force_login(self.user)
        c = Collaborator.objects.create(name="Ana", phone_prefix="333")
        c.phones.create(kind="extension", number="4099", primary=True)

    def test_off_by_default(self):
        page = self.client.get("/contacts/")
        self.assertContains(page, ">333 40 99</a>")
        self.assertContains(page, 'data-copy="333 40 99"')

    def test_on_shows_and_copies_it(self):
        self.user.show_phone_country = True
        self.user.save()
        page = self.client.get("/contacts/")
        self.assertContains(page, ">(+238) 333 40 99</a>")
        self.assertContains(page, 'data-copy="(+238) 333 40 99"')

    def test_needs_the_prefix_shown(self):
        self.user.show_phone_country, self.user.show_phone_prefix = True, False
        self.user.save()
        self.assertContains(self.client.get("/contacts/"), ">4099</a>")

    def test_the_copy_buttons_have_their_own_column(self):
        self.assertContains(self.client.get("/contacts/"), 'class="copy-col', count=2)
