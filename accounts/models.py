from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    """A technician. Requesters never log in (they are contacts.Collaborator)."""

    THEMES = [("flag", _("Cape Verde flag")), ("logo", _("Município do Sal logo"))]
    MODES = [("system", _("System")), ("light", _("Light")), ("dark", _("Dark"))]
    DATE_FORMATS = [("dmy", "21/12/2026"), ("mdy", "12/21/2026"), ("ymd", "2026-12-21")]
    TIME_FORMATS = [("24", "14:30"), ("12", "2:30 PM")]
    WEEK_STARTS = [("mon", _("Monday")), ("sun", _("Sunday"))]
    # How people without a photo are drawn (common/avatars.py).
    AVATAR_STYLES = [("initials", _("Coloured initials")), ("gradient", _("Initials on a gradient")),
                     ("mono", _("Monochrome initials")), ("pattern", _("Generated pattern")),
                     ("shapes", _("Geometric shapes")), ("pixel", _("Pixel faces"))]

    display_name = models.CharField(_("name"), max_length=120, blank=True)
    avatar = models.ImageField(_("profile picture"), upload_to="avatars/", blank=True)
    language = models.CharField(_("language"), max_length=5, blank=True)
    theme = models.CharField(_("color theme"), max_length=10, choices=THEMES, default="flag")
    color_mode = models.CharField(_("light / dark"), max_length=10, choices=MODES, default="system")
    date_format = models.CharField(_("date format"), max_length=3, choices=DATE_FORMATS, default="dmy")
    time_format = models.CharField(_("time format"), max_length=2, choices=TIME_FORMATS, default="24")
    week_start = models.CharField(_("week starts on"), max_length=3, choices=WEEK_STARTS, default="mon")
    phone_prefix = models.CharField(_("default phone prefix"), max_length=6, blank=True)
    show_phone_prefix = models.BooleanField(_("show extensions with their prefix"), default=False)
    show_phone_country = models.BooleanField(_("show the country code on extensions"), default=False)
    avatar_style = models.CharField(_("avatars"), max_length=10, choices=AVATAR_STYLES, default="initials")

    def __str__(self):
        return self.name

    @property
    def name(self):
        return self.display_name or self.get_full_name() or self.username

    @property
    def initials(self):
        parts = self.name.split()
        return "".join(p[0] for p in parts[:2]).upper() or "?"
