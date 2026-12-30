from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    """A technician. Requesters never log in (they are contacts.Collaborator)."""

    THEMES = [("flag", _("Cape Verde flag")), ("logo", _("Município do Sal logo")), ("ocean", _("Ocean")),
              ("forest", _("Forest")), ("sunset", _("Sunset")), ("grape", _("Grape")), ("graphite", _("Graphite")),
              ("plumber", _("Plumber")), ("hacker", _("Hacker"))]
    MODES = [("system", _("System")), ("light", _("Light")), ("dark", _("Dark")), ("amoled", _("AMOLED"))]
    DATE_FORMATS = [("dmy", "21/12/2026"), ("mdy", "12/21/2026"), ("ymd", "2026-12-21")]
    TIME_FORMATS = [("24", "14:30"), ("12", "2:30 PM")]
    WEEK_STARTS = [("mon", _("Monday")), ("sun", _("Sunday"))]
    # The page the app opens on (after logging in, and from the installed app).
    START_PAGES = [("dashboard", _("Dashboard")), ("ticket_list", _("Help desk")), ("article_list", _("Knowledge base")),
                   ("reminder_list", _("Reminders")), ("contact_list", _("Contacts")), ("equipment_list", _("Inventory"))]
    NEW_TECHNICIAN = [("me", _("Me")), ("none", _("No one yet"))]
    # How long a login lasts on a device before asking for the password again (seconds; 0: until the browser closes).
    SESSION_LENGTHS = [(0, _("Until the browser is closed")), (60 * 60 * 24, _("1 day")), (60 * 60 * 24 * 7, _("1 week")),
                       (60 * 60 * 24 * 14, _("2 weeks")), (60 * 60 * 24 * 30, _("30 days"))]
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
    start_page = models.CharField(_("opens on"), max_length=20, choices=START_PAGES, default="dashboard")
    new_ticket_technician = models.CharField(_("technician of a new ticket"), max_length=4, choices=NEW_TECHNICIAN, default="me")
    new_ticket_priority = models.CharField(_("priority of a new ticket"), max_length=10, default="normal")
    session_length = models.PositiveIntegerField(_("stay logged in"), choices=SESSION_LENGTHS, default=60 * 60 * 24 * 14)
    # What the account may do, besides seeing (logging in, is_active, is the "see" switch): add new things, change
    # what exists, delete or archive it. Superusers may always do everything, and manage everyone's
    # (Preferences → Technicians; accounts/access.py lists which address needs which).
    may_add = models.BooleanField(_("may add"), default=True)
    may_change = models.BooleanField(_("may change"), default=True)
    may_delete = models.BooleanField(_("may delete"), default=True)

    def __str__(self):
        return self.name

    @property
    def can_add(self):
        return self.is_superuser or self.may_add

    @property
    def can_change(self):
        return self.is_superuser or self.may_change

    @property
    def can_delete(self):
        return self.is_superuser or self.may_delete

    @property
    def has_all(self):
        return self.can_add and self.can_change and self.can_delete

    @property
    def access_badge(self):
        """A short name for what a limited account may do, for its badge; None with every permission."""
        if self.has_all:
            return None
        key = (self.can_add, self.can_change, self.can_delete)
        return {
            (False, False, False): _("View only"),
            (True, False, False): _("Sees and adds"),
            (False, True, False): _("Sees and changes"),
            (False, False, True): _("Sees and deletes"),
            (True, True, False): _("Doesn't delete"),
            (True, False, True): _("Doesn't change"),
            (False, True, True): _("Doesn't add"),
        }[key]

    @property
    def name(self):
        return self.display_name or self.get_full_name() or self.username

    @property
    def initials(self):
        parts = self.name.split()
        return "".join(p[0] for p in parts[:2]).upper() or "?"


class LoginFailure(models.Model):
    """A wrong password, for slowing down guessing (accounts/throttle.py). Kept for a day."""

    username = models.CharField(max_length=150, db_index=True)
    ip = models.CharField(max_length=45, db_index=True)
    at = models.DateTimeField(auto_now_add=True, db_index=True)
