"""The Export and import page."""
import re
import shutil
import time
import uuid
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from common.models import Attachment, FileGroup, FileTag
from contacts.models import Collaborator
from inventory.models import Equipment
from knowledge.models import Article, Tag
from reminders.models import Reminder
from tickets.models import Ticket

from .backup import SECTIONS, BackupError, import_backup, import_records
from .sheets import IMPORTABLE, export_workbook, read_spreadsheet

LABELS = {
    "contacts": (gettext_lazy("Contacts"), "users"),
    "inventory": (gettext_lazy("Inventory"), "box"),
    "tickets": (gettext_lazy("Tickets"), "ticket"),
    "knowledge": (gettext_lazy("Knowledge base"), "book"),
    "reminders": (gettext_lazy("Your reminders"), "bell"),
}
KEEP_UPLOADS = 24 * 3600  # an unconfirmed import file is removed after a day
TOKEN = re.compile(r"^[0-9a-f]{32}\.(zip|xlsx|csv)$")


def _sections(request):
    counts = {
        "contacts": Collaborator.objects.count(), "inventory": Equipment.objects.count(),
        "tickets": Ticket.objects.count(), "knowledge": Article.objects.count(),
        "reminders": Reminder.objects.filter(owner=request.user).count(),
    }
    return [{"key": k, "label": LABELS[k][0], "icon": LABELS[k][1], "count": counts[k],
             "importable_from_sheet": k in IMPORTABLE} for k in SECTIONS]


def data_page(request):
    from . import snapshot
    return render(request, "transfer/index.html", {"sections": _sections(request), "clear_word": _("DELETE"),
                                                   "restore_word": _("RESTORE"), "snapshot_available": snapshot.available()})


class _Removed:
    """A file that takes its folder with it once it has been sent."""

    def __init__(self, path):
        self.path, self.fh = Path(path), open(path, "rb")

    def read(self, *args):
        return self.fh.read(*args)

    def close(self):
        self.fh.close()
        shutil.rmtree(self.path.parent, ignore_errors=True)


@require_POST
def snapshot_download(request):
    """The complete copy (transfer/snapshot.py). It holds the accounts' password hashes: asks for the password."""
    from . import snapshot
    if not request.user.check_password(request.POST.get("password", "")):
        messages.error(request, _("The copy wasn't made: the password didn't match."))
        return redirect(f"{reverse('data')}#snapshot")
    try:
        path = snapshot.make()
    except snapshot.SnapshotError as e:
        messages.error(request, str(e))
        return redirect("data")
    name = f"noesis-{timezone.localtime():%Y-%m-%d-%H%M}-complete-copy.zip"
    return FileResponse(_Removed(path), as_attachment=True, filename=name, content_type="application/zip")


def _restore(request, upload):
    """Shared by the data page and the first-run page: check, restore, log out. Returns a response."""
    from django.contrib.auth import logout

    from . import snapshot
    _clean_uploads()
    _uploads().mkdir(parents=True, exist_ok=True)
    path = _uploads() / f"{uuid.uuid4().hex}.zip"
    with open(path, "wb") as out:
        for chunk in upload.chunks():
            out.write(chunk)
    try:
        info = snapshot.restore(path)
    except snapshot.SnapshotError as e:
        messages.error(request, str(e))
        return None
    finally:
        path.unlink(missing_ok=True)
    logout(request)
    messages.success(request, _("The complete copy from %(when)s (Noesis %(version)s) was restored. Log in with one of its accounts. "
                                "What was here before was kept in %(aside)s.")
                     % {"when": (info.get("created") or "")[:10], "version": info.get("version", "?"), "aside": info["aside"].name})
    return redirect("login")


@require_POST
def snapshot_restore(request):
    word = _("RESTORE")
    if request.POST.get("confirm", "").strip().casefold() != word.casefold() or not request.user.check_password(request.POST.get("password", "")):
        messages.error(request, _("Nothing was restored. To confirm, type %(word)s and your password.") % {"word": word})
        return redirect(f"{reverse('data')}#snapshot")
    upload = request.FILES.get("file")
    if not upload:
        messages.error(request, _("Choose the complete copy (.zip) to restore."))
        return redirect(f"{reverse('data')}#snapshot")
    return _restore(request, upload) or redirect(f"{reverse('data')}#snapshot")


@require_POST
def data_clear(request):
    """Delete every ticket, contact, device, article and the person's reminders, with their attached files.

    For starting again after trying the app out. Accounts, passwords, preferences and profile photos stay.
    Asks for a typed word and the password, so a stray click (or a page left open) can't do it.
    """
    word = _("DELETE")
    typed = request.POST.get("confirm", "").strip()
    if typed.casefold() != word.casefold() or not request.user.check_password(request.POST.get("password", "")):
        messages.error(request, _("Nothing was deleted. To confirm, type %(word)s and your password.") % {"word": word})
        return redirect("data")
    files = set(Attachment.objects.values_list("file", flat=True))
    with transaction.atomic():
        Attachment.objects.all().delete()
        FileGroup.objects.all().delete()
        FileTag.objects.all().delete()
        Ticket.objects.all().delete()  # with their work log and links
        Article.objects.all().delete()  # with their history
        Tag.objects.all().delete()
        Collaborator.objects.all().delete()  # with their phones and e-mails
        Equipment.objects.all().delete()  # with their links
        Reminder.objects.filter(owner=request.user).delete()
    for name in files:
        try:
            default_storage.delete(name)
        except OSError:
            pass  # already gone
    shutil.rmtree(Path(settings.MEDIA_ROOT) / "previews", ignore_errors=True)  # PDFs made from office files
    messages.success(request, _("All data was deleted. Accounts and preferences were kept."))
    return redirect("data")


def data_export(request):
    chosen = [s for s in request.GET.getlist("section") if s in SECTIONS]
    fmt = request.GET.get("format", "zip")
    if not chosen or fmt not in ("zip", "xlsx"):
        messages.error(request, _("Choose at least one kind of data to export."))
        return redirect("data")
    part = "all" if len(chosen) == len(SECTIONS) else "-".join(chosen)
    name = f"noesis-{timezone.localdate():%Y-%m-%d}-{part}.{fmt}"
    if fmt == "zip":
        from .backup import export_backup

        out = export_backup(chosen, request.user)
    else:
        out = export_workbook(chosen, request.user)
    return FileResponse(out, as_attachment=True, filename=name)


def _uploads():
    """Where uploaded files wait between the preview and the confirmation."""
    return Path(settings.IMPORT_DIR)


def _clean_uploads():
    if _uploads().exists():
        for f in _uploads().iterdir():
            if f.is_file() and time.time() - f.stat().st_mtime > KEEP_UPLOADS:
                f.unlink(missing_ok=True)


def _run(path, user, sections, dry_run):
    """Import (or preview) the uploaded file at `path`. Returns (report, manifest or None)."""
    with open(path, "rb") as fh:
        if path.suffix == ".zip":
            return import_backup(fh, user, sections, dry_run)
        data = read_spreadsheet(fh, path.name)
        if sections is not None:
            data = {k: v for k, v in data.items() if k in sections}
        return import_records(data, user, dry_run), None


def _sections_report(report, chosen=None):
    out = []
    for key in SECTIONS:
        if key in report.sections:
            s = report.sections[key]
            out.append({"key": key, "label": LABELS[key][0], "icon": LABELS[key][1], "added": s["added"],
                        "skipped": s["skipped"], "checked": chosen is None or key in chosen})
    return out


@require_POST
def data_import(request):
    """Step 1: upload a file and see what it would add. Nothing is saved yet."""
    upload = request.FILES.get("file")
    ext = (upload.name.rsplit(".", 1)[-1].lower() if upload and "." in upload.name else "")
    if not upload or ext not in ("zip", "xlsx", "csv"):
        messages.error(request, _("Choose a Noesis backup (.zip) or a spreadsheet (.xlsx or .csv)."))
        return redirect("data")
    _clean_uploads()
    _uploads().mkdir(parents=True, exist_ok=True)
    token = f"{uuid.uuid4().hex}.{ext}"
    path = _uploads() / token
    with open(path, "wb") as fh:
        for chunk in upload.chunks():
            fh.write(chunk)
    try:
        report, manifest = _run(path, request.user, None, dry_run=True)
    except BackupError as e:
        path.unlink(missing_ok=True)
        messages.error(request, str(e))
        return redirect("data")
    return render(request, "transfer/preview.html", {
        "token": token, "file_name": upload.name, "manifest": manifest, "report": report,
        "sections": _sections_report(report),
    })


@require_POST
def data_import_confirm(request):
    """Step 2: import what the preview showed, for the sections still ticked."""
    token = request.POST.get("token", "")
    path = _uploads() / token
    if not TOKEN.match(token) or not path.is_file():
        messages.error(request, _("That import has expired. Choose the file again."))
        return redirect("data")
    chosen = [s for s in request.POST.getlist("section") if s in SECTIONS]
    if not chosen:
        messages.error(request, _("Nothing was imported: no kind of data was ticked."))
        path.unlink(missing_ok=True)
        return redirect("data")
    try:
        report, manifest = _run(path, request.user, chosen, dry_run=False)
    except BackupError as e:
        messages.error(request, str(e))
        return redirect("data")
    finally:
        path.unlink(missing_ok=True)
    return render(request, "transfer/preview.html", {
        "done": True, "file_name": request.POST.get("file_name", ""), "manifest": manifest, "report": report,
        "sections": _sections_report(report, chosen),
    })
