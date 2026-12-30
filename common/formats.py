"""Dates and times in each technician's own format (Preferences → Date and time).

UserPreferencesMiddleware calls activate() for every request; the template filters in
common/templatetags/noesis.py (|day, |stamp, |clock…) and the date pickers read from here.
The printed paper form keeps dd/mm/yyyy: it is the office's form, not a screen."""
from contextvars import ContextVar

from django.utils import formats, timezone

# Django date format strings for each choice. "M" is the short month name in the page's language.
DATE = {
    "dmy": {"num": "d/m/Y", "long": "d M Y", "short": "d M"},
    "mdy": {"num": "m/d/Y", "long": "M j, Y", "short": "M j"},
    "ymd": {"num": "Y-m-d", "long": "Y-m-d", "short": "m-d"},
}
TIME = {"24": "H:i", "12": "g:i A"}
# The same for the date picker (flatpickr tokens).
PICKER_DATE = {"dmy": "d/m/Y", "mdy": "m/d/Y", "ymd": "Y-m-d"}
PICKER_TIME = {"24": "H:i", "12": "h:i K"}

DEFAULT = {"date": "dmy", "time": "24", "week": "mon", "avatar": "initials"}
_current = ContextVar("noesis_formats", default=DEFAULT)


def activate(user=None):
    """Use this technician's choices for the rest of the request."""
    prefs = dict(DEFAULT)
    if user is not None and getattr(user, "is_authenticated", False):
        prefs = {"date": user.date_format or "dmy", "time": user.time_format or "24", "week": user.week_start or "mon",
                 "avatar": getattr(user, "avatar_style", "") or "initials"}  # how avatars are drawn (common/avatars.py)
    _current.set(prefs)
    return prefs


def current():
    return _current.get()


def _local(value):
    if hasattr(value, "tzinfo") and hasattr(value, "hour") and timezone.is_aware(value):
        return timezone.localtime(value)
    return value


def date(value, style="long"):
    if not value:
        return ""
    return formats.date_format(_local(value), DATE[current()["date"]][style])


def time(value):
    if value in (None, ""):
        return ""
    return formats.time_format(_local(value), TIME[current()["time"]])


def datetime(value, style="long"):
    if not value:
        return ""
    value = _local(value)
    return f"{date(value, style)}, {time(value)}"


def picker():
    """Settings for the date pickers on this page (data-* attributes on <body>)."""
    p = current()
    return {"date": PICKER_DATE[p["date"]], "time": PICKER_TIME[p["time"]], "h24": p["time"] == "24",
            "week": 0 if p["week"] == "sun" else 1}
