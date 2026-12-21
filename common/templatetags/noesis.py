from django import template
from django.utils.safestring import mark_safe

from common import markdown

from common import formats

register = template.Library()


@register.filter
def md(text):
    """Render Markdown to sanitised HTML."""
    return mark_safe(markdown.render(text))


@register.inclusion_tag("components/md_editor.html")
def md_editor(field, rows=6, placeholder="", reuse="", ticket=None):
    """Markdown editor: Write / Preview tabs, paste or drop images and files.

    reuse="log" or "observations" adds a "Reuse text" list with what was written before.
    """
    return {"field": field, "rows": rows, "placeholder": placeholder, "reuse": reuse, "ticket": ticket}


@register.simple_tag(takes_context=True)
def query(context, **kwargs):
    """Current query string with some keys replaced (for filter links)."""
    params = context["request"].GET.copy()
    for k, v in kwargs.items():
        if v in (None, ""):
            params.pop(k, None)
        else:
            params[k] = v
    return "?" + params.urlencode() if params else "?"


@register.inclusion_tag("components/icon.html")
def icon(name, cls="h-4 w-4"):
    """Inline SVG icon from components/icon.html: {% icon "plus" %}."""
    return {"name": name, "cls": cls}


# What each kind of thing looks like: one icon per equipment type and type of request,
# so a row says what it is before it is read. Colors are in theme.css (.hue-*, .prio-*, .eq-*).
KIND_ICONS = {"desktop": "desktop", "laptop": "laptop", "printer": "printer", "scanner": "scanner",
              "monitor": "monitor", "network": "router", "phone": "phone"}
CATEGORY_ICONS = {"fault": "zap", "software": "app", "network": "wifi", "printing": "printer", "email": "mail",
                  "system": "layers", "install": "download", "maintenance": "wrench", "security": "shield",
                  "access": "key"}
PRIORITY_ICONS = {"low": "arrow-down", "normal": "equal", "high": "arrow-up", "critical": "alert"}
AVATAR_HUES = 8


@register.filter
def kind_icon(kind):
    """Icon for an equipment type (inventory.models.KINDS)."""
    return KIND_ICONS.get(kind, "box")


@register.filter
def category_icon(category):
    """Icon for a type of request (tickets.models.CATEGORIES)."""
    return CATEGORY_ICONS.get(category, "tag")


@register.filter
def priority_icon(priority):
    return PRIORITY_ICONS.get(priority, "equal")


@register.filter
def initials(name):
    """"Ana Maria Lopes" -> "AL": first and last word."""
    words = [w for w in (name or "").split() if w[:1].isalpha()]
    if not words:
        return "?"
    return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()


@register.filter
def avatar_hue(name):
    """A stable color for a person, picked from their name: av-0 … av-7."""
    n = sum(ord(ch) * (i + 1) for i, ch in enumerate((name or "").strip().casefold()))
    return f"av-{n % AVATAR_HUES}"


# Dates and times in the technician's chosen format (common/formats.py).
@register.filter
def day(value, style="long"):
    """21 Dez 2026 · Dez 21, 2026 · 2026-12-21. style: long, short (no year) or num."""
    return formats.date(value, style)


@register.filter
def stamp(value, style="long"):
    """Date and time: 21 Dez 2026, 14:30."""
    return formats.datetime(value, style)


@register.filter
def clock(value):
    """14:30 or 2:30 PM."""
    return formats.time(value)


@register.simple_tag
def picker_attrs():
    """data-* attributes on <body> that the date pickers read."""
    from django.utils.html import format_html
    p = formats.picker()
    from django.utils.translation import gettext as _
    return format_html('data-date-format="{}" data-time-format="{}" data-time-24="{}" data-week-start="{}" '
                       'data-now-label="{}" data-today-label="{}" data-year-letters="{}"',
                       p["date"], p["time"], "1" if p["h24"] else "0", p["week"], _("Now"), _("Today"),
                       # placeholder letters: dd/mm/yyyy, in Portuguese dd/mm/aaaa
                       _("yyyy"))
