from datetime import datetime, time, timedelta

from django import template
from django.utils import formats, timezone
from django.utils.translation import gettext as _

from common import formats as noesis_formats

register = template.Library()

START_OF_DAY = time(8, 0)  # the working day starts at 08:00 (SPEC §8)


def due_choices(now=None):
    """Quick choices for when: in an hour, tomorrow morning, next Monday morning, in a week. Local time."""
    now = timezone.localtime(now)
    today = now.date()
    at = lambda d: datetime.combine(d, START_OF_DAY)  # noqa: E731
    monday = today + timedelta(days=(7 - today.weekday()) or 7)
    hour = (now + timedelta(hours=1)).replace(second=0, microsecond=0, tzinfo=None)
    return [
        (_("In an hour"), hour),
        (_("Tomorrow 08:00"), at(today + timedelta(days=1))),
        (_("Monday 08:00"), at(monday)),
        (_("In a week"), at(today + timedelta(days=7))),
    ]


@register.inclusion_tag("reminders/_due.html")
def due_field(field):
    return {"field": field, "choices": [(label, value.strftime("%Y-%m-%dT%H:%M")) for label, value in due_choices()]}


@register.filter
def when(value):
    """"Today, 14:00", "Tomorrow, 08:00", "Yesterday, 09:30", or the date."""
    local = timezone.localtime(value)
    days = (local.date() - timezone.localdate()).days
    hour = noesis_formats.time(local)
    if days == 0:
        return _("Today, %(time)s") % {"time": hour}
    if days == 1:
        return _("Tomorrow, %(time)s") % {"time": hour}
    if days == -1:
        return _("Yesterday, %(time)s") % {"time": hour}
    return noesis_formats.date(local, "long" if local.year != timezone.localdate().year else "short") + ", " + hour
