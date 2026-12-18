"""Knowledge base (SPEC §3): a fix written once and found again, instead of typed again on every ticket."""
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from tickets.models import CATEGORIES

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
    category = models.CharField(_("type of request"), max_length=20, choices=CATEGORIES, blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="articles", verbose_name=_("tags"))
    applies_to = models.CharField(_("equipment models"), max_length=300, blank=True,
                                  help_text=_("Separated by commas. Tickets for these models suggest this article."))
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
    def model_list(self):
        seen = {}
        for m in self.applies_to.split(","):
            m = " ".join(m.split())
            if m:
                seen.setdefault(m.casefold(), m)
        return list(seen.values())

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
        """Articles that may help with a ticket: same equipment model first, then the same type of request."""
        model = " ".join((ticket.eq_model or "").split()).casefold()
        category = ticket.category if ticket.category != "other" else ""
        if not model and not category:
            return []
        cond = models.Q(category=category) if category else models.Q(pk__in=[])
        if model:
            cond |= models.Q(applies_to__icontains=model)
        found = cls.objects.filter(cond).exclude(tickets=ticket).distinct()
        scored = []
        for a in found:
            same_model = model and model in {m.casefold() for m in a.model_list}
            if same_model or (category and a.category == category):
                scored.append((not same_model, a.category != category, -a.updated_at.timestamp(), a))
        return [s[-1] for s in sorted(scored, key=lambda s: s[:3])[:limit]]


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
