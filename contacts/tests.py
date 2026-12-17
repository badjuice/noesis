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
