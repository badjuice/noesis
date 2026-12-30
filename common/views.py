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
from django.utils.translation import gettext_lazy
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
    response = FileResponse(fh, content_type=att.content_type, as_attachment=not inline, filename=att.name)  # the name it was given
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    # A stored file never changes under its address: let the browser keep it for a day instead of asking again.
    response["Cache-Control"] = "private, max-age=86400"
    return response


def file_info(request, pk):
    """What the viewer's "More info" shows about a stored file: its names, description, kind, size, when and by
    whom it was attached, where it belongs, and what the file says about itself (Attachment.meta)."""
    from django.template.defaultfilters import filesizeformat

    from . import formats
    from .models import file_meta

    att = get_object_or_404(Attachment.objects.select_related("uploaded_by", "ticket", "tag", "group__tag"), pk=pk)
    meta = att.meta
    if not meta and att.file and (att.is_image or att.content_type == "application/pdf"):
        try:
            with att.file.open("rb") as fh:
                meta = file_meta(fh.read(), att.content_type)
            Attachment.objects.filter(pk=att.pk).update(meta=meta)
        except OSError:
            meta = {}
    rows = []
    add = lambda label, value: rows.append([str(label), str(value)]) if value not in (None, "") else None
    add(_("Original name"), att.meta.get("uploaded_as") or att.original_name)
    kind = att.extension.upper() or att.content_type
    add(_("Kind"), f"{kind} · {att.content_type}" if att.extension else kind)
    add(_("Size"), filesizeformat(att.size))
    add(_("Attached"), formats.datetime(att.uploaded_at, "long"))
    add(_("Attached by"), att.uploaded_by.name if att.uploaded_by else "")
    if att.kind == "signed_form":
        add(_("Role"), _("Signed form"))
    if att.ticket:
        add(_("Ticket"), f"{att.ticket.code} · {att.ticket.title}")
    if att.group_id:
        files = list(att.group.files.order_by("position", "pk").values_list("pk", flat=True))
        tops = sorted([*[(g.order, -g.created_at.timestamp(), "g", g.pk) for g in att.ticket.file_groups.all()],
                       *[(a.order, -a.uploaded_at.timestamp(), "f", a.pk) for a in att.ticket.attachments.filter(group=None)]]) if att.ticket else []
        groups = [pk for *_rest, kind, pk in tops if kind == "g"]
        parts = [_("Group %(g)s") % {"g": groups.index(att.group_id) + 1}] if att.group_id in groups else []
        parts += [att.group.name] if att.group.name else []
        parts.append(_("File %(n)s of %(of)s") % {"n": files.index(att.pk) + 1, "of": len(files)})
        add(_("Group"), " · ".join(parts))  # Group 2 · Photos of the fault · File 3 of 5
    if att.shown_tag:
        add(_("Tag"), att.shown_tag.name)
    if meta.get("width"):
        add(_("Dimensions"), f"{meta['width']} × {meta['height']} px")
    if meta.get("format") and meta["format"].lower() != att.extension.lower():
        add(_("Original format"), meta["format"])  # pictures are kept as WebP; this is what was attached
    add(_("Frames"), meta.get("frames", ""))
    add(_("Taken"), meta.get("taken", "").replace(":", "-", 2))
    add(_("Camera"), " ".join(v for v in (meta.get("camera_make", ""), meta.get("camera_model", "")) if v))
    add(_("Program"), meta.get("software", "") or meta.get("creator", ""))
    add(_("Pages"), meta.get("pages", ""))
    add(_("Document title"), meta.get("title", "") if meta.get("title") not in ("Scanned Image",) else "")
    created = meta.get("created", "")
    if len(created) >= 8:
        add(_("Created"), f"{created[:4]}-{created[4:6]}-{created[6:8]}" + (f" {created[8:10]}:{created[10:12]}" if len(created) >= 12 else ""))
    add(_("Made with"), meta.get("producer", "") if meta.get("producer") != meta.get("creator") else "")
    add(_("Fingerprint (SHA-256)"), att.sha256[:16] + "…")
    return JsonResponse({"name": att.name, "description": att.description, "rows": rows})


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


def serve_thumbnail(request, pk):
    """A small picture of a file, for thumbnails and the hover preview: a photo made smaller, or the first page
    of a PDF or an office document."""
    att = get_object_or_404(Attachment, pk=pk)
    if att.is_image:  # ?w=s: the small one for lists
        path = previews.image_thumbnail(att, previews.SMALL_WIDTH if request.GET.get("w") == "s" else previews.THUMB_WIDTH)
    else:
        path = previews.thumbnail(att)
    if not path:
        raise Http404
    response = FileResponse(path.open("rb"), content_type="image/webp")
    response["Cache-Control"] = "private, max-age=86400"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def serve_media(request, path):
    """Other stored files (profile pictures). Only for logged-in users, like everything else."""
    root = Path(settings.MEDIA_ROOT).resolve()
    target = (root / path).resolve()
    if root not in target.parents or not target.is_file() or target.parts[len(root.parts)] in ("attachments", "previews"):
        raise Http404
    response = FileResponse(target.open("rb"))
    # Profile pictures get a new random name when changed, so a kept copy is never out of date.
    response["Cache-Control"] = "private, max-age=2592000"
    return response


# What Noesis is built with, for the credits page: (name, what it does here, its site).
BUILT_WITH = [
    ("Django", gettext_lazy("the web framework: pages, forms, the database"), "https://www.djangoproject.com/"),
    ("HTMX", gettext_lazy("lists and forms that refresh without reloading the page"), "https://htmx.org/"),
    ("Tailwind CSS", gettext_lazy("the styles"), "https://tailwindcss.com/"),
    ("CodeMirror", gettext_lazy("the live Markdown editor"), "https://codemirror.net/"),
    ("Python-Markdown · Pygments · nh3", gettext_lazy("saved text shown formatted, code coloured, and kept safe"), "https://python-markdown.github.io/"),
    ("Turndown", gettext_lazy("pasted web pages turned into Markdown"), "https://github.com/mixmark-io/turndown"),
    ("flatpickr", gettext_lazy("the date pickers"), "https://flatpickr.js.org/"),
    ("Pillow", gettext_lazy("pictures: smaller copies, sizes, camera details"), "https://python-pillow.org/"),
    ("openpyxl", gettext_lazy("spreadsheets to export and import"), "https://openpyxl.readthedocs.io/"),
    ("LibreOffice", gettext_lazy("Word, Excel and PowerPoint files shown in the viewer"), "https://www.libreoffice.org/"),
    ("Geist", gettext_lazy("the typeface"), "https://vercel.com/font"),
    ("esbuild · WhiteNoise · Gunicorn", gettext_lazy("building and serving the app"), "https://esbuild.github.io/"),
]


def credits(request):
    """Who made Noesis, where it comes from, what it is built with, and where its data lives."""
    return render(request, "credits.html", {"built_with": BUILT_WITH})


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
