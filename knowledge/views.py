from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from common.markdown import attachment_ids
from common.models import Attachment
from common.suggest import suggestions
from tickets.models import Ticket

from .forms import ArticleForm
from .models import Article, Revision, Tag


def _indent(text, first, rest):
    lines = text.strip().splitlines() or [""]
    return "\n".join([first + lines[0]] + [(rest + line) if line.strip() else "" for line in lines[1:]])


def draft_from_ticket(t):
    """The start of an article written from a ticket: the problem, the steps of the work log, the observations.

    Only a start: names and details that belong to that one ticket are for the technician to remove.
    """
    parts = [f"## {_('Problem')}", t.description.strip() or t.title]
    steps = [e.text for e in t.log.filter(is_event=False).order_by("created_at", "id") if e.text.strip()]
    if steps:
        parts += [f"## {_('Solution')}", "\n".join(_indent(s, f"{i}. ", "   ") for i, s in enumerate(steps, 1))]
    if t.observations.strip():
        parts += [f"## {_('Notes')}", t.observations.strip()]
    return "\n\n".join(parts) + "\n"


def search_articles(qs, q):
    if not q:
        return qs
    return qs.filter(Q(title__icontains=q) | Q(body__icontains=q) | Q(tags__name__icontains=q)
                     | Q(sources__icontains=q)).distinct()


def article_list(request):
    q = request.GET.get("q", "").strip()
    tag = request.GET.get("tag", "").strip()
    qs = search_articles(Article.objects.prefetch_related("tags"), q)
    if tag:
        qs = qs.filter(tags__name__iexact=tag)
    articles = qs.distinct()
    context = {"articles": articles, "count": articles.count(), "q": q, "tag": tag,
               "filtered": bool(q or tag), "total": Article.objects.count()}
    if request.headers.get("HX-Request"):
        return render(request, "knowledge/_results.html", context)
    context["tags"] = Tag.objects.annotate(n=Count("articles")).filter(n__gt=0).order_by("name")
    return render(request, "knowledge/list.html", context)


def article_detail(request, pk):
    a = get_object_or_404(Article.objects.select_related("created_by", "updated_by"), pk=pk)
    return render(request, "knowledge/detail.html", {
        "a": a,
        "tickets": a.tickets.order_by("-number"),
        "revisions": a.revisions.count(),
    })


def article_edit(request, pk=None):
    a = get_object_or_404(Article, pk=pk) if pk else Article()
    source = None
    if not pk:
        number = request.POST.get("ticket") or request.GET.get("ticket") or ""
        source = Ticket.objects.filter(number=number).first() if number.isdigit() else None
    initial = {}
    if source and request.method != "POST":
        tags = [str(source.get_category_display()) if source.category not in ("", "other") else "", source.eq_model]
        initial = {"title": source.title, "tags_text": ", ".join(t.strip() for t in tags if t.strip()),
                   "body": draft_from_ticket(source)}

    form = ArticleForm(request.POST or None, instance=a, initial=initial)
    if request.method == "POST" and form.is_valid():
        changed = not pk or form.has_changed()
        with transaction.atomic():
            a = form.save(commit=False)
            if changed:
                a.updated_by, a.updated_at = request.user, timezone.now()
            if not pk:
                a.created_by, a.created_at = request.user, a.updated_at
            a.save()
            form.save_tags(a)
            if source:
                a.tickets.add(source)
            # Files pasted into the article belong to it, unless they already belong to a ticket or device.
            ids = attachment_ids(a.body)
            if ids:
                Attachment.objects.filter(pk__in=ids, ticket__isnull=True, equipment__isnull=True,
                                          article__isnull=True).update(article=a)
            last = a.revisions.first()
            if not last or (last.title, last.body, last.sources) != (a.title, a.body, a.sources):
                a.snapshot(request.user)
        messages.success(request, _("Article saved."))
        return redirect(a)
    return render(request, "knowledge/form.html", {
        "form": form, "a": a, "source": source, "suggestions": suggestions(),
        "known_tags": Tag.objects.annotate(n=Count("articles")).filter(n__gt=0).order_by("-n", "name")[:20],
    })


@require_POST
def article_delete(request, pk):
    a = get_object_or_404(Article, pk=pk)
    a.delete()
    messages.success(request, _("Article deleted."))
    return redirect("article_list")


def article_history(request, pk):
    a = get_object_or_404(Article, pk=pk)
    revisions = list(a.revisions.select_related("edited_by"))
    shown = None
    rev = request.GET.get("rev", "")
    if rev.isdigit():
        shown = next((r for r in revisions if r.pk == int(rev)), None)
    if shown is None and revisions:
        shown = revisions[0]
    return render(request, "knowledge/history.html", {
        "a": a, "revisions": revisions, "shown": shown, "is_current": shown is not None and shown == revisions[0],
    })


@require_POST
def article_restore(request, pk, rev):
    a = get_object_or_404(Article, pk=pk)
    r = get_object_or_404(Revision, pk=rev, article=a)
    a.title, a.body, a.sources = r.title, r.body, r.sources
    a.updated_by, a.updated_at = request.user, timezone.now()
    a.save()
    a.snapshot(request.user)
    messages.success(request, _("The version of %(date)s is back.") % {
        "date": timezone.localtime(r.edited_at).strftime("%d/%m/%Y %H:%M")})
    return redirect(a)
