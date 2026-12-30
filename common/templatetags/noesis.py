import re

from django import template
from django.template.loader import render_to_string
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

from common import formats, markdown, phones

register = template.Library()


@register.filter
def md(text):
    """Render Markdown to sanitised HTML."""
    return mark_safe(markdown.render(text))


@register.inclusion_tag("components/md_editor.html")
def md_editor(field, rows=6, placeholder="", reuse="", ticket=None):
    """Markdown editor: plain text and Markdown (live preview) views, paste or drop images and files.

    reuse="log" or "observations" adds a "Reuse text" list with what was written before.
    """
    from django.conf import settings
    return {"field": field, "rows": rows, "placeholder": placeholder, "reuse": reuse, "ticket": ticket,
            "max_bytes": settings.UPLOAD_MAX_BYTES, "max_mb": settings.UPLOAD_MAX_BYTES // (1024 * 1024)}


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


@register.filter
def phone(number, prefix=""):
    """A phone number as people read it: (+238) 991 23 45, or 333 40 99 for an extension shown with its
    prefix ({{ p|phone:c.phone_prefix }}). See common/phones.py."""
    return phones.display(number, prefix or "")


class ChangedNode(template.Node):
    def __init__(self, change, original, current):
        self.change, self.original, self.current = change, original, current

    def render(self, context):
        change = self.change.resolve(context, ignore_failures=True)
        original = self.original.render(context)
        if not change:
            return original
        current = self.current.render(context) if self.current is not None else conditional_escape(change["now"])
        return render_to_string("components/changed.html", {
            "original": mark_safe(original), "current": mark_safe(current),
            "orig_text": change["orig"], "now_text": change["now"]})


@register.tag
def changed(parser, token):
    """A value the linked contact or device has changed since the ticket recorded it (Ticket.changes):

        {% changed changes.req_department %}{{ t.req_department }}{% current %}…{% endchanged %}

    Without a change, only the first part shows. With one, both are written: the page shows the ticket's
    own value (striped badge, an icon, the new value on hover) or the current one, by the toggle on top.
    {% current %} is optional: without it the new value shows as plain text.
    """
    bits = token.split_contents()
    if len(bits) != 2:
        raise template.TemplateSyntaxError("{% changed <change> %}")
    original = parser.parse(("current", "endchanged"))
    current = None
    if parser.next_token().contents == "current":
        current = parser.parse(("endchanged",))
        parser.delete_first_token()
    return ChangedNode(parser.compile_filter(bits[1]), original, current)


@register.filter
def file_icon(att):
    """The icon for an attached file: picture, PDF / text / Word, spreadsheet, presentation, video, audio, or a plain file."""
    t = getattr(att, "content_type", "") or ""
    if getattr(att, "is_image", False) or t.startswith("image/"):
        return "image"
    if t == "application/pdf" or t.startswith("text/"):
        return "file-text"
    if t.startswith("video/"):
        return "film"
    if t.startswith("audio/"):
        return "music"
    ext = (getattr(att, "extension", "") or "")
    if ext in ("xls", "xlsx", "xlsm", "xlt", "xltx", "ods"):
        return "file-sheet"
    if ext in ("ppt", "pptx", "pptm", "pps", "ppsx", "odp"):
        return "file-slides"
    if ext in ("doc", "docx", "docm", "dot", "dotx", "odt", "rtf"):
        return "file-text"
    return "file"


@register.filter
def phone_parts(text):
    """Each number of a box that holds several ("4009 / 4015"), to show each with its own link and copy button."""
    return phones.split(text)


@register.filter
def email_parts(text):
    """Each address of a box that holds several."""
    return phones.split_emails(text)


@register.filter
def phone_copy(number, prefix=""):
    """The number the copy button copies: an extension with a prefix becomes the whole line (333 40 99)."""
    return phones.copy_text(number, prefix or "")


@register.filter
def tel(number, prefix=""):
    """The tel: link for a phone number (an extension with a prefix dials the direct line)."""
    return phones.tel_uri(number, prefix or "")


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
# The icon beside a field's label, on forms and on the pages that show the record. Tickets copy the
# requester's and the device's fields as req_* and eq_*: they share the contact's and the device's icons.
FIELD_ICONS = {
    "number": "ticket", "order_number": "file-text", "priority": "flag", "assignee": "wrench", "title": "message",
    "opened": "calendar", "closed": "check-circle", "category": "tag", "category_other": "tag", "status": "activity",
    "result": "activity", "description": "message", "observations": "file-text", "notes": "file-text",
    "name": "user", "phone_prefix": "phone", "role": "briefcase", "department": "building", "office": "map-pin", "phone": "phone",
    "email": "mail", "kind": "monitor", "kind_other": "monitor", "alias": "tag", "brand": "package", "model": "cpu",
    "asset_code": "barcode", "serial": "hash", "os": "app", "operating_system": "app", "location": "map-pin",
    "assigned_to": "user", "owner": "shield", "phones": "phone", "emails": "mail", "links": "link",
    "tags": "tag", "body": "file-text", "text": "message", "due_at": "calendar", "ticket": "ticket",
}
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
def field_icon(name):
    """{{ form.req_phone.name|field_icon }} → "phone"; "" when the field has none."""
    name = str(name or "")
    return FIELD_ICONS.get(name) or FIELD_ICONS.get(re.sub(r"^(req|eq)_", "", name), "")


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


@register.simple_tag
def avatar(name, size="", extra="", style=None):
    """A person without a photo, in the style chosen in Preferences: {% avatar c.name "avatar-sm" %}.
    style= draws one style whatever the choice (the examples in Preferences)."""
    from common import avatars
    return avatars.render(name, style or formats.current().get("avatar", "initials"), size, extra)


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


# Dropdowns with a mark for the chosen value: {% iconselect "priority" %}<select …>…</select>{% endiconselect %}
# The mark sits inside the box on the left and follows the choice (static/js/app.js setupIconSelects).
OPTION = re.compile(r'<option value="([^"]*)"([^>]*)>')
STATIC_SELECT_ICONS = {"sort": "sliders", "user": "user", "language": "globe", "link": "link", "result": "check-circle"}


def _select_mark(kind, value):
    from django.template.loader import render_to_string
    from django.utils.html import format_html

    def svg(name, cls="h-4 w-4"):
        return render_to_string("components/icon.html", {"name": name, "cls": cls})

    if kind == "priority" and not value:
        return mark_safe(svg("chevrons"))
    if kind == "priority":
        return format_html('<span class="prio prio-{}">{}</span>', value or "normal", mark_safe(svg(priority_icon(value or "normal"))))
    if kind == "eq_kind":
        return format_html('<span class="hue-icon hue-inventory">{}</span>', mark_safe(svg(kind_icon(value))))
    if kind == "category":
        return mark_safe(svg(category_icon(value)))
    if kind == "status":
        return format_html('<span class="status st-{}"></span>', value or "none")
    if kind == "eq_status":
        return format_html('<span class="eq eq-{} inline-flex"></span>', value or "retired")
    if kind == "user":
        return mark_safe(svg("user-x" if value == "" else "user"))
    if kind == "language":
        return mark_safe(render_to_string("components/flag.html", {"code": value}))
    if kind == "link_kind":
        return mark_safe(render_to_string("components/link_icon.html", {"kind": value}))
    return mark_safe(svg(STATIC_SELECT_ICONS.get(kind, "chevrons")))


class IconSelectNode(template.Node):
    def __init__(self, kind, nodelist):
        self.kind, self.nodelist = kind, nodelist

    def render(self, context):
        kind = self.kind.resolve(context)
        inner = self.nodelist.render(context)
        if not kind:
            return inner
        options = OPTION.findall(inner)
        chosen = next((v for v, rest in options if "selected" in rest), options[0][0] if options else "")
        marks = "".join(
            f'<span data-v="{conditional_escape(v)}"{"" if v == chosen else " hidden"}>{_select_mark(kind, v)}</span>'
            for v in dict.fromkeys(v for v, _rest in options))
        return mark_safe(f'<div class="icon-select" data-icon-select><span class="select-mark" aria-hidden="true">{marks}</span>{inner}</div>')


@register.tag
def iconselect(parser, token):
    bits = token.split_contents()
    nodelist = parser.parse(("endiconselect",))
    parser.delete_first_token()
    return IconSelectNode(parser.compile_filter(bits[1]), nodelist)
