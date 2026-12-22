"""Markdown rendering shared by every big text field."""
import re
from html import escape, unescape

import markdown as md
import nh3
from django.utils.translation import gettext as _
from markdown.extensions import Extension
from markdown.inlinepatterns import SimpleTagInlineProcessor
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.token import STANDARD_TYPES
from pygments.util import ClassNotFound

# #T-0001 / #L-0001 become links to the ticket (legacy L- records arrive in a later version).
MENTION = re.compile(r"(?<![\w/\[])#T-(\d{4,})\b")
ATTACHMENT_URL = re.compile(r"/files/a/(\d+)/")

ALLOWED_TAGS = {
    "p", "br", "hr", "strong", "em", "del", "code", "pre", "blockquote", "ul", "ol", "li",
    "h1", "h2", "h3", "h4", "h5", "h6", "a", "img", "table", "thead", "tbody", "tr", "th", "td", "span",
}
ALLOWED_ATTRS = {"a": {"href", "title"}, "img": {"src", "alt", "title"}, "th": {"align"}, "td": {"align"},
                 "span": {"data-task"}, "pre": {"data-lang"}}
# Code colors come from Pygments' short class names (k = keyword, s = string…), styled in theme.css.
CODE_CLASSES = {c for c in STANDARD_TYPES.values() if c}
ALLOWED_CLASSES = {"li": {"task"}, "span": {"task-box", "task-done", "sr-only", *CODE_CLASSES},
                   "a": {"ref", "ref-ticket", "ref-article"}}


class _Strikethrough(Extension):
    """~~text~~ is struck through."""

    def extendMarkdown(self, md_):
        md_.inlinePatterns.register(SimpleTagInlineProcessor(r"(~~)(?=\S)(.+?)(?<=\S)~~", "del"), "strike", 65)


# Blocks start where the editor shows them starting, without needing an empty line first:
# - "---", "***" or "___" on a line of its own is a horizontal line. Standard Markdown would make the
#   line above it a heading instead, which surprises everyone who writes "text, then a line".
# - a list item right under a line of text starts a list (Python-Markdown would keep it in the paragraph).
RULE = re.compile(r"^ {0,3}([-*_])(?: *\1){2,} *$")
LIST_ITEM = re.compile(r"^ {0,3}(?:[-*+]|\d{1,9}[.)])[ \t]+\S")


def _blocks_like_the_editor(text):
    out, fence = [], None
    for line in text.split("\n"):
        f = FENCE.match(line)
        prev = out[-1] if out else ""
        if f:
            fence = None if fence == f.group(1) else (fence or f.group(1))
        elif not fence and prev.strip():
            rule = RULE.match(line)
            starts_list = LIST_ITEM.match(line) and not LIST_ITEM.match(prev) and not prev.startswith((" ", "\t", ">"))
            if rule or (starts_list and not RULE.match(prev)):
                out.append("")
        out.append(line)
    return "\n".join(out)


CODE_BLOCK = re.compile(r'<pre><code(?: class="language-([^"]+)")?>(.*?)</code></pre>', re.S)


def _code_blocks(html):
    """```python blocks: colored by Pygments, with the language kept for the label and the copy button."""
    def block(m):
        lang, code = (m.group(1) or "").strip(), unescape(m.group(2))
        try:
            body = highlight(code, get_lexer_by_name(lang), HtmlFormatter(nowrap=True)) if lang else escape(code, quote=False)
        except ClassNotFound:
            body = escape(code, quote=False)
        attr = f' data-lang="{escape(lang)}"' if lang else ""
        return f"<pre{attr}><code>{body.rstrip(chr(10))}</code></pre>"
    return CODE_BLOCK.sub(block, html)


# Links to a ticket or an article stand out as a badge.
REF_LINK = re.compile(r'<a href="/(tickets|kb)/(\d+)/"')


def _refs(html):
    return REF_LINK.sub(lambda m: f'<a class="ref ref-{"ticket" if m.group(1) == "tickets" else "article"}" href="/{m.group(1)}/{m.group(2)}/"', html)


# "- [ ] to do" / "- [x] done" list items, after Markdown has made them <li> (with <p> in loose lists).
TASK = re.compile("<li>(\\s*<p>)?\\[([ xX])\\]\\s+\ue000(\\d+)\ue001")


def _titles(text):
    """Titles of the mentioned tickets that exist, in one query."""
    numbers = {int(n) for n in MENTION.findall(text)}
    if not numbers:
        return {}
    from tickets.models import Ticket  # tickets imports this module

    return dict(Ticket.objects.filter(number__in=numbers).values_list("number", "title"))


def _tasks(html):
    def box(m):
        done = m.group(2) != " "
        label = _("done") if done else _("to do")
        return (f'<li class="task">{m.group(1) or ""}<span class="task-box{" task-done" if done else ""}" '
                f'data-task="{m.group(3)}"><span class="sr-only">{label}: </span></span>')
    return TASK_MARK.sub("", TASK.sub(box, html))


def render(text):
    """Markdown → safe HTML. Raw HTML in the input is stripped, not trusted."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")  # browsers send text boxes with \r\n
    titles = _titles(text)

    def mention(m):
        number = int(m.group(1))
        if number not in titles:
            return "\\" + m.group(0)  # no such ticket: plain text, not a broken link (nor a heading)
        title = " ".join(titles[number].replace('"', "'").replace("\\", "/").split())
        return f'[#T-{m.group(1)}](/tickets/{number}/ "{title}")'

    source = _blocks_like_the_editor(MENTION.sub(mention, _mark_tasks(text)))
    html = md.markdown(source, extensions=["fenced_code", "tables", "sane_lists", "nl2br", _Strikethrough()])
    return nh3.clean(_refs(_code_blocks(_tasks(html))), tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, allowed_classes=ALLOWED_CLASSES,
                     url_schemes={"http", "https", "mailto"}, link_rel="noopener noreferrer")


def attachment_ids(*texts):
    """Attachment ids referenced by Markdown text (images and file links pasted into it)."""
    ids = set()
    for t in texts:
        ids.update(int(i) for i in ATTACHMENT_URL.findall(t or ""))
    return ids



# A checklist line in the source: "- [ ] text", "1. [x] text", also inside "> ". Not inside fenced code.
TASK_LINE = re.compile(r"^(\s*(?:>\s*)*(?:[-*+]|\d+[.)])\s+)\[([ xX])\]([ \t]+)(?=\S)")
FENCE = re.compile(r"^\s*(```|~~~)")
# render() marks each checklist line with its number, so a box always points at its own line.
TASK_MARK = re.compile("\ue000(\\d+)\ue001")


def _task_lines(lines):
    """(line number, match) for each checklist line, in order."""
    fence = None
    for i, line in enumerate(lines):
        f = FENCE.match(line)
        if f:
            fence = None if fence == f.group(1) else (fence or f.group(1))
            continue
        m = None if fence else TASK_LINE.match(line)
        if m:
            yield i, m


def _mark_tasks(text):
    lines = text.split("\n")
    for n, (i, m) in enumerate(_task_lines(lines)):
        lines[i] = lines[i][:m.end()] + f"\ue000{n}\ue001" + lines[i][m.end():]
    return "\n".join(lines)


def set_task(text, index, done):
    """Tick or untick checklist item number `index` (the data-task of its box).

    Returns the new text, or None when there is no such item (the text changed since it was shown).
    """
    lines = (text or "").split("\n")
    for n, (i, m) in enumerate(_task_lines(lines)):
        if n == index:
            lines[i] = lines[i][:m.start(2)] + ("x" if done else " ") + lines[i][m.end(2):]
            return "\n".join(lines)
    return None
