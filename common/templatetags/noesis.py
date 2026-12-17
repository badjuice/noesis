from django import template
from django.utils.safestring import mark_safe

from common import markdown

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
