from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from common import phones


class Collaborator(models.Model):
    """A person the IT team supports. Never logs in. Only the name is required."""

    name = models.CharField(_("name"), max_length=150)
    role = models.CharField(_("role / function"), max_length=120, blank=True)
    department = models.CharField(_("department / service"), max_length=150, blank=True)
    office = models.CharField(_("office"), max_length=120, blank=True)
    phone_prefix = models.CharField(
        _("phone prefix"), max_length=6, blank=True,
        help_text=_("The prefix before the extensions, such as 333: 333 4099 is filed as the extension 4099."))
    notes = models.TextField(_("notes"), blank=True)
    archived = models.BooleanField(_("archived"), default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("contact_detail", args=[self.pk])

    @staticmethod
    def _pick(items, preferred_kinds):
        """Primary first, then the preferred kinds, then whatever is there."""
        items = list(items)
        return (next((i for i in items if i.primary), None)
                or next((i for i in items if i.kind in preferred_kinds), None)
                or (items[0] if items else None))

    @property
    def primary_phone(self):
        """The phone that goes on the printed form."""
        return self._pick(self.phones.all(), ("extension", "institutional"))

    @property
    def primary_email(self):
        return self._pick(self.emails.all(), ("institutional",))

    def form_data(self):
        """The values copied onto a ticket's requester section."""
        phone, email = self.primary_phone, self.primary_email
        return {
            "id": self.pk,
            "name": self.name,
            "role": self.role,
            "department": self.department,
            "phone": phone.number if phone else "",
            "email": email.address if email else "",
        }


class Phone(models.Model):
    KINDS = [
        ("extension", _("Extension")),
        ("institutional", _("Institutional")),
        ("mobile", _("Mobile")),
        ("personal", _("Personal")),
        ("other", _("Other")),
    ]
    collaborator = models.ForeignKey(Collaborator, on_delete=models.CASCADE, related_name="phones")
    kind = models.CharField(_("type"), max_length=20, choices=KINDS, default="extension")
    number = models.CharField(_("number"), max_length=40)
    primary = models.BooleanField(_("primary"), default=False)

    class Meta:
        ordering = ["-primary", "id"]

    def __str__(self):
        return self.number

    def save(self, *args, **kwargs):
        # A direct line (333 4099) is filed as its extension: the office prefix is implied.
        ext = phones.extension(self.number, self.collaborator.phone_prefix if self.collaborator_id else "")
        if ext:
            self.number, self.kind = ext, "extension"
        super().save(*args, **kwargs)


class Email(models.Model):
    KINDS = [("institutional", _("Institutional")), ("personal", _("Personal")), ("other", _("Other"))]
    collaborator = models.ForeignKey(Collaborator, on_delete=models.CASCADE, related_name="emails")
    kind = models.CharField(_("type"), max_length=20, choices=KINDS, default="institutional")
    address = models.EmailField(_("e-mail"))
    primary = models.BooleanField(_("primary"), default=False)

    class Meta:
        ordering = ["-primary", "id"]

    def __str__(self):
        return self.address
