"""Knowledge base (SPEC §3): a fix written once and found again, instead of typed again on every ticket."""
import re
import unicodedata
from urllib.parse import urlsplit

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

URL = re.compile(r"https?://[^\s<>]+")
# What may sit between a source's label and its address: "Dell manual — https://…", "Dell manual: https://…"
LABEL_TRIM = " \t-–—|:·,;"


def clean_tag(name):
    return " ".join((name or "").split())[:40]


class Tag(models.Model):
    """Kept as first typed; "Impressora" and "impressora" are the same tag."""

    name = models.CharField(_("name"), max_length=40, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @classmethod
    def get(cls, name):
        name = clean_tag(name)
        # Compared in Python: SQLite only ignores case for plain ASCII letters ("Ação" / "AÇÃO").
        key = name.casefold()
        return next((t for t in cls.objects.all() if t.name.casefold() == key), None) or cls.objects.create(name=name)


class Article(models.Model):
    title = models.CharField(_("title"), max_length=200)
    body = models.TextField(_("article"))
    tags = models.ManyToManyField(Tag, blank=True, related_name="articles", verbose_name=_("tags"))
    sources = models.TextField(_("sources"), blank=True,
                               help_text=_("One per line: a name and a web address, or just a citation."))
    tickets = models.ManyToManyField("tickets.Ticket", blank=True, related_name="articles", verbose_name=_("tickets"))
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-updated_at", "-pk"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("article_detail", args=[self.pk])

    @property
    def source_list(self):
        """[{"label", "url"}] from the sources text. A line without an address is a citation (url is "")."""
        out = []
        for line in self.sources.splitlines():
            line = line.strip()
            if not line:
                continue
            m = URL.search(line)
            if not m:
                out.append({"label": line, "url": ""})
                continue
            url = m.group(0).rstrip(".,;)")
            label = (line[:m.start()] + " " + line[m.end():]).strip(LABEL_TRIM + ".()")
            out.append({"label": " ".join(label.split()) or urlsplit(url).netloc, "url": url})
        return out

    def snapshot(self, user):
        """Keep this version in the history (called after every save)."""
        return Revision.objects.create(article=self, title=self.title, body=self.body, sources=self.sources,
                                       edited_by=user, edited_at=self.updated_at)

    @classmethod
    def suggested_for(cls, ticket, limit=3):
        """Articles that may help with a ticket, by what the ticket says.

        A tag found in the ticket (its summary, description, equipment, type of request) counts most, then
        words of the article's title found in the ticket's summary. Articles already linked are left out.
        """
        text = _words(" ".join(str(v) for v in (
            ticket.title, ticket.description, ticket.eq_brand, ticket.eq_model,
            ticket.get_eq_kind_display() if ticket.eq_kind else "",
            ticket.get_category_display() if ticket.category not in ("", "other") else "")))
        summary = set(_words(ticket.title).split())
        if not text.strip():
            return []
        padded = f" {text} "
        scored = []
        for a in cls.objects.exclude(tickets=ticket).prefetch_related("tags"):
            tags = sum(1 for t in a.tags.all() if _words(t.name).strip() and f" {_words(t.name)} " in padded)
            title = sum(1 for w in set(_words(a.title).split()) if len(w) > 3 and w in summary)
            if tags or title >= 2:
                scored.append((-tags, -title, -a.updated_at.timestamp(), a))
        return [s[-1] for s in sorted(scored, key=lambda s: s[:3])[:limit]]


def _words(text):
    """Lower case, no accents, words only: "Impressão HP-M404" → "impressao hp m404"."""
    text = unicodedata.normalize("NFKD", str(text or "").casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", text))


class Revision(models.Model):
    """A saved version of an article. The newest one is what the article says now."""

    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="revisions")
    title = models.CharField(max_length=200)
    body = models.TextField()
    sources = models.TextField(blank=True)
    edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    edited_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-edited_at", "-pk"]
