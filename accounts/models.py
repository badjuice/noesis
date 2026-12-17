from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    """A technician. Requesters never log in (they are contacts.Collaborator)."""

    THEMES = [("flag", _("Cape Verde flag")), ("logo", _("Município do Sal logo"))]
    MODES = [("system", _("System")), ("light", _("Light")), ("dark", _("Dark"))]

    display_name = models.CharField(_("name"), max_length=120, blank=True)
    avatar = models.ImageField(_("profile picture"), upload_to="avatars/", blank=True)
    language = models.CharField(_("language"), max_length=5, blank=True)
    theme = models.CharField(_("color theme"), max_length=10, choices=THEMES, default="flag")
    color_mode = models.CharField(_("light / dark"), max_length=10, choices=MODES, default="system")

    def __str__(self):
        return self.name

    @property
    def name(self):
        return self.display_name or self.get_full_name() or self.username

    @property
    def initials(self):
        parts = self.name.split()
        return "".join(p[0] for p in parts[:2]).upper() or "?"
