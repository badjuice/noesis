from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from . import markdown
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


def serve_attachment(request, pk, name=None):
    att = get_object_or_404(Attachment, pk=pk)
    try:
        fh = att.file.open("rb")
    except FileNotFoundError:
        raise Http404
    inline = att.is_image or att.content_type == "application/pdf"
    response = FileResponse(fh, content_type=att.content_type, as_attachment=not inline, filename=att.original_name)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    return response


def serve_media(request, path):
    """Other stored files (profile pictures). Only for logged-in users, like everything else."""
    root = Path(settings.MEDIA_ROOT).resolve()
    target = (root / path).resolve()
    if root not in target.parents or not target.is_file() or target.parts[len(root.parts)] == "attachments":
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
