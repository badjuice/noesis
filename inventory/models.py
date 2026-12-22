from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

def normalize_code(value):
    """Asset codes and serial numbers are compared and stored in one form:
    trimmed, single spaces, upper case. "cms-0087 " and "CMS-0087" are the same label."""
    return " ".join((value or "").split()).upper()


KINDS = [
    ("desktop", _("Desktop")),
    ("laptop", _("Laptop")),
    ("printer", _("Printer")),
    ("scanner", _("Scanner")),
    ("monitor", _("Monitor")),
    ("network", _("Network")),
    ("phone", _("Phone")),
    ("other", _("Other")),
]
# The operating system field only exists for these kinds (SPEC §3).
COMPUTER_KINDS = {"desktop", "laptop"}


class Equipment(models.Model):
    STATUSES = [
        ("in_use", _("In use")),
        ("in_stock", _("In stock")),
        ("in_repair", _("In repair")),
        ("retired", _("Retired")),
    ]

    asset_code = models.CharField(_("N.º Património / Inventário"), max_length=60, blank=True)
    alias = models.CharField(_("alias"), max_length=80, blank=True,
                             help_text=_("The name people know it by, like “Computador de Reuniões”."))
    kind = models.CharField(_("type"), max_length=20, choices=KINDS)
    kind_other = models.CharField(_("other type"), max_length=60, blank=True)
    brand = models.CharField(_("brand"), max_length=80, blank=True)
    model = models.CharField(_("model"), max_length=120, blank=True)
    serial = models.CharField(_("serial number"), max_length=80, blank=True)
    operating_system = models.CharField(_("operating system"), max_length=80, blank=True)
    location = models.CharField(_("location / office"), max_length=150, blank=True)
    personal = models.BooleanField(_("personal device"), default=False,
                                   help_text=_("It belongs to the person who uses it, not to the institution."))
    assigned_to = models.ForeignKey("contacts.Collaborator", verbose_name=_("used by"), null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="equipment")
    status = models.CharField(_("status"), max_length=20, choices=STATUSES, default="in_use")
    notes = models.TextField(_("notes"), blank=True)
    archived = models.BooleanField(_("archived"), default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["kind", "brand", "model"]
        constraints = [
            models.UniqueConstraint(fields=["asset_code"], condition=~Q(asset_code=""), name="unique_asset_code"),
            models.UniqueConstraint(fields=["serial"], condition=~Q(serial=""), name="unique_serial"),
        ]

    def __str__(self):
        label = self.title
        return f"{label} ({self.asset_code})" if self.asset_code else label

    @property
    def make(self):
        """Brand and model: "Acme Book 14"."""
        return " ".join(p for p in (self.brand, self.model) if p)

    @property
    def title(self):
        """What the device is called: its alias, else brand and model, else its type."""
        return self.alias or self.make or self.kind_label

    def get_absolute_url(self):
        return reverse("equipment_detail", args=[self.pk])

    @property
    def has_os(self):
        return self.kind in COMPUTER_KINDS

    @property
    def kind_label(self):
        return self.kind_other if self.kind == "other" and self.kind_other else self.get_kind_display()

    def save(self, *args, **kwargs):
        self.asset_code = normalize_code(self.asset_code)
        self.serial = normalize_code(self.serial)
        if not self.has_os:
            self.operating_system = ""
        if self.kind != "other":
            self.kind_other = ""
        super().save(*args, **kwargs)

    def form_data(self):
        """The values copied onto a ticket's equipment section."""
        return {
            "id": self.pk,
            "kind": self.kind,
            "kind_other": self.kind_other,
            "brand": self.brand,
            "model": self.model,
            "asset_code": self.asset_code,
            "serial": self.serial,
            "os": self.operating_system,
            "location": self.location,
            "personal": self.personal,
        }


class EquipmentLink(models.Model):
    """Useful links for a device: documentation, drivers, manuals."""

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="links")
    label = models.CharField(_("label"), max_length=120)
    url = models.URLField(_("URL"), max_length=500)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.label
