"""In-app previews of office documents (Word, Excel, PowerPoint and the like).

The browser can show a PDF but not a .docx, so LibreOffice, run headless, turns the file into a PDF once; the
PDF is kept under MEDIA_ROOT/previews/<sha256>.pdf and served from then on. Conversion starts as soon as such a
file is attached (in the background) and again on demand if it isn't ready. Without LibreOffice (running from
source without it installed) there's no preview and the viewer offers the download, as for any other file.
"""
import fcntl
import logging
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from django.conf import settings

log = logging.getLogger(__name__)

OFFICE = {
    "doc", "docx", "docm", "dot", "dotx", "odt", "rtf",    # text
    "xls", "xlsx", "xlsm", "xlt", "xltx", "ods",          # spreadsheets
    "ppt", "pptx", "pptm", "pps", "ppsx", "odp",          # presentations
}
TIMEOUT = 120  # seconds; a long presentation can take a while the first time


def soffice():
    return shutil.which("soffice") or shutil.which("libreoffice")


def available():
    return bool(soffice())


def folder():
    path = Path(settings.MEDIA_ROOT) / "previews"
    path.mkdir(parents=True, exist_ok=True)
    return path


def cached(att):
    path = folder() / f"{att.sha256}.pdf"
    return path if path.is_file() and path.stat().st_size else None


def convert(att):
    """The PDF made from this attachment, converting it first if needed. None if it can't be made."""
    if att.extension not in OFFICE or not att.file:
        return None
    done = cached(att)
    if done or not available():
        return done
    # One conversion at a time: LibreOffice is heavy, and two requests for the same file shouldn't both run it.
    with open(folder() / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            done = cached(att)
            if done:
                return done
            with tempfile.TemporaryDirectory(prefix="noesis-preview-") as tmp:
                src = Path(tmp) / f"source.{att.extension}"
                with att.file.open("rb") as fh, open(src, "wb") as out:
                    shutil.copyfileobj(fh, out)
                cmd = [soffice(), f"-env:UserInstallation=file://{tmp}/profile", "--headless", "--norestore",
                       "--nolockcheck", "--convert-to", "pdf", "--outdir", tmp, str(src)]
                try:
                    subprocess.run(cmd, cwd=tmp, timeout=TIMEOUT, check=False, capture_output=True,
                                   env={**os.environ, "HOME": tmp})
                except (OSError, subprocess.SubprocessError) as e:
                    log.warning("preview of attachment %s failed: %s", att.pk, e)
                    return None
                made = Path(tmp) / "source.pdf"
                if not made.is_file() or not made.stat().st_size:
                    log.warning("preview of attachment %s: LibreOffice made no PDF", att.pk)
                    return None
                target = folder() / f"{att.sha256}.pdf"
                partial = target.with_suffix(".part")
                shutil.copyfile(made, partial)
                os.replace(partial, target)
                return target
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def warm(att):
    """Start making the preview now, so it's ready by the time someone opens the file."""
    if att.extension in OFFICE and available() and not cached(att):
        threading.Thread(target=convert, args=(att,), daemon=True).start()
