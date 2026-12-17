"""Markdown rendering shared by every big text field."""
import re

import markdown as md
import nh3

# #T-0001 / #L-0001 become links to the ticket (legacy L- records arrive in a later version).
MENTION = re.compile(r"(?<![\w/\[])#T-(\d{4,})\b")
ATTACHMENT_URL = re.compile(r"/files/a/(\d+)/")

ALLOWED_TAGS = {
    "p", "br", "hr", "strong", "em", "del", "code", "pre", "blockquote", "ul", "ol", "li",
    "h1", "h2", "h3", "h4", "h5", "h6", "a", "img", "table", "thead", "tbody", "tr", "th", "td",
}
ALLOWED_ATTRS = {"a": {"href", "title"}, "img": {"src", "alt", "title"}, "th": {"align"}, "td": {"align"}}


def _mention(match):
    number = int(match.group(1))
    return f"[#T-{match.group(1)}](/tickets/{number}/)"


def render(text):
    """Markdown → safe HTML. Raw HTML in the input is stripped, not trusted."""
    if not text:
        return ""
    html = md.markdown(MENTION.sub(_mention, text), extensions=["fenced_code", "tables", "sane_lists", "nl2br"])
    return nh3.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, url_schemes={"http", "https", "mailto"},
                     link_rel="noopener noreferrer")


def attachment_ids(*texts):
    """Attachment ids referenced by Markdown text (images and file links pasted into it)."""
    ids = set()
    for t in texts:
        ids.update(int(i) for i in ATTACHMENT_URL.findall(t or ""))
    return ids
