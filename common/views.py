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
