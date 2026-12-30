import re
from pathlib import Path
from urllib.parse import urlencode

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from . import markdown, previews
from .models import Attachment
from .whatsnew import releases


@require_POST
def upload(request):
    """Upload from a Markdown editor (paste, drop or pick). Returns JSON for the editor to insert."""
    f = request.FILES.get("file")
    if not f:
        return JsonResponse({"error": _("No file received.")}, status=400)
    if f.size > settings.UPLOAD_MAX_BYTES:
        mb = settings.UPLOAD_MAX_BYTES // (1024 * 1024)
        return JsonResponse({"error": _("File is larger than %(mb)s MB.") % {"mb": mb}}, status=413)
    att = Attachment.from_upload(f, request.user)
    return JsonResponse({"id": att.pk, "url": att.url, "name": att.original_name, "is_image": att.is_image})


# Types the in-app viewer shows (static/js/app.js VIEWERS); anything else is downloaded. Never HTML or SVG.
INLINE_TYPES = ("image/", "video/", "audio/", "application/pdf", "text/plain", "text/csv", "text/markdown")


@xframe_options_sameorigin  # the viewer shows PDFs in a frame of this page
def serve_attachment(request, pk, name=None):
    att = get_object_or_404(Attachment, pk=pk)
    try:
        fh = att.file.open("rb")
    except FileNotFoundError:
        raise Http404
    shown = (att.is_image or att.content_type.startswith(INLINE_TYPES)) and "svg" not in att.content_type
    inline = shown and not request.GET.get("download")
    response = FileResponse(fh, content_type=att.content_type, as_attachment=not inline, filename=att.original_name)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    return response


@xframe_options_sameorigin
def serve_preview(request, pk):
    """A Word, Excel or PowerPoint file as a PDF, for the viewer (common/previews.py). ?check=1 makes it first
    and says whether it worked, so the viewer can offer the download instead when it didn't."""
    att = get_object_or_404(Attachment, pk=pk)
    if not att.is_office:
        raise Http404
    pdf = previews.convert(att)
    if request.GET.get("check"):
        return JsonResponse({"ok": bool(pdf)})
    if not pdf:
        raise Http404
    name = att.original_name.rsplit(".", 1)[0] + ".pdf"
    response = FileResponse(pdf.open("rb"), content_type="application/pdf", filename=name)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    return response


def serve_media(request, path):
    """Other stored files (profile pictures). Only for logged-in users, like everything else."""
    root = Path(settings.MEDIA_ROOT).resolve()
    target = (root / path).resolve()
    if root not in target.parents or not target.is_file() or target.parts[len(root.parts)] in ("attachments", "previews"):
        raise Http404
    return FileResponse(target.open("rb"))


def whats_new(request):
    """Short, plain-language changelog for the people using the app."""
    return render(request, "whats_new.html", {"releases": releases(translation.get_language())})


@require_POST
def preview(request):
    return HttpResponse(markdown.render(request.POST.get("text", "")) or f'<p class="text-muted-foreground">{_("Nothing to preview.")}</p>')


@require_POST
def toggle_task(request):
    """Tick or untick a checklist box in saved Markdown (data-tasks="kind:id" on the page, the box's number).

    Closed tickets stay as they are; reminders belong to their owner; articles keep the change in their history.
    """
    from django.utils import timezone

    from contacts.models import Collaborator
    from inventory.models import Equipment
    from knowledge.models import Article
    from reminders.models import Reminder
    from tickets.models import Ticket, WorkLogEntry

    kind, _sep, key = request.POST.get("target", "").partition(":")
    index, done = request.POST.get("index", ""), request.POST.get("done") == "1"
    if not key.isdigit() or not index.isdigit():
        return JsonResponse({"error": "bad request"}, status=400)
    after = None
    if kind in ("description", "observations"):
        obj, field = get_object_or_404(Ticket, number=key), kind
        ticket = obj
    elif kind == "log":
        obj, field = get_object_or_404(WorkLogEntry.objects.select_related("ticket"), pk=key, is_event=False), "text"
        ticket = obj.ticket
    else:
        ticket = None
        if kind == "article":
            obj, field = get_object_or_404(Article, pk=key), "body"

            def after():
                obj.updated_by, obj.updated_at = request.user, timezone.now()
                obj.save(update_fields=["updated_by", "updated_at"])
                obj.snapshot(request.user)
        elif kind == "reminder":
            obj, field = get_object_or_404(Reminder, pk=key, owner=request.user), "text"
        elif kind == "contact":
            obj, field = get_object_or_404(Collaborator, pk=key), "notes"
        elif kind == "equipment":
            obj, field = get_object_or_404(Equipment, pk=key), "notes"
        else:
            return JsonResponse({"error": "bad request"}, status=400)
    if ticket is not None and ticket.is_closed:
        return JsonResponse({"error": _("This ticket is closed.")}, status=403)
    text = markdown.set_task(getattr(obj, field), int(index), done)
    if text is None:
        return JsonResponse({"error": _("The text changed. Reload the page.")}, status=409)
    if text != getattr(obj, field):
        setattr(obj, field, text)
        obj.save(update_fields=[field] + (["updated_at"] if hasattr(obj, "updated_at") and kind != "article" else []))
        if after:
            after()
    return JsonResponse({"done": done})


# Each kind of record keeps its color from the sidebar (theme.css .hue-*).
SEARCH_HUES = {"tickets": "hue-tickets", "articles": "hue-knowledge", "contacts": "hue-contacts", "devices": "hue-inventory"}
TICKET_CODE = re.compile(r"^(?:T-|#)0*([0-9]+)$", re.I)


def search(request):
    """One search for tickets, articles, contacts and devices: a dropdown under the top bar, or a page."""
    from contacts.models import Collaborator
    from contacts.views import search_contacts
    from inventory.models import Equipment
    from inventory.views import search_equipment
    from knowledge.models import Article
    from knowledge.views import search_articles
    from tickets.models import Ticket

    q = request.GET.get("q", "").strip()
    quick = bool(request.headers.get("HX-Request"))
    if q and not quick:
        m = TICKET_CODE.match(q)
        ticket = m and Ticket.objects.filter(number=int(m.group(1))).first()
        if ticket:
            return redirect(ticket)
    groups = []
    if q:
        per_group = 4 if quick else 8
        sources = [
            ("tickets", _("Help desk"), "ticket", "ticket_list",
             Ticket.objects.search(q).select_related("assignee").order_by("-opened_at")),
            ("articles", _("Knowledge base"), "book", "article_list",
             search_articles(Article.objects.prefetch_related("tags"), q).order_by("-updated_at")),
            ("contacts", _("Contacts"), "users", "contact_list",
             search_contacts(Collaborator.objects.filter(archived=False), q).order_by("name")),
            ("devices", _("Inventory"), "box", "equipment_list",
             search_equipment(Equipment.objects.filter(archived=False).select_related("assigned_to"), q)
             .order_by("asset_code")),
        ]
        for key, label, icon, list_name, qs in sources:
            total = qs.count()
            if total:
                groups.append({"key": key, "label": label, "icon": icon, "hue": SEARCH_HUES[key], "total": total,
                               "items": list(qs[:per_group]), "more": total > per_group,
                               "list_url": f"{reverse(list_name)}?{urlencode({'q': q})}"})
    context = {"q": q, "groups": groups, "total": sum(g["total"] for g in groups)}
    return render(request, "common/_search_pop.html" if quick else "common/search.html", context)


def csrf_failure(request, reason=""):
    """A form was sent with a stale or missing security token: usually a page left open across a
    login, logout or restart, or sent again with the back button. Say so and offer a reload,
    instead of Django's bare "403 Forbidden"."""
    if request.headers.get("HX-Request"):
        # An HTMX action from an out-of-date page: reload it, which brings a fresh token.
        return HttpResponse(status=403, headers={"HX-Refresh": "true"})
    if request.user.is_authenticated and request.path in (reverse("login"), reverse("setup")):
        # Already signed in (a second tab, or the back button after logging in): just go on.
        nxt = request.POST.get("next") or request.GET.get("next")
        ok = nxt and url_has_allowed_host_and_scheme(nxt, {request.get_host()}, request.is_secure())
        return redirect(nxt if ok else "dashboard")
    retry = request.get_full_path()
    referer = request.headers.get("Referer", "")
    if referer and url_has_allowed_host_and_scheme(referer, {request.get_host()}, request.is_secure()):
        retry = referer
    return render(request, "403_csrf.html", {"retry": retry}, status=403)
