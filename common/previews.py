"""In-app previews of office documents (Word, Excel, PowerPoint and the like).

The browser can show a PDF but not a .docx, so LibreOffice, run headless, turns the file into a PDF once; the
PDF is kept under MEDIA_ROOT/previews/<sha256>.pdf and served from then on. A PDF or such a document also gets
a small picture of its first page, MEDIA_ROOT/previews/<sha256>.thumb.webp, shown when the pointer rests on
its thumbnail (thumbnail()). Conversion starts as soon as such a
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


THUMB_WIDTH = 480  # px: the hover box is about half that, so it stays sharp on a high-density screen


def has_thumbnail(att):
    return bool(att.file) and (att.extension in OFFICE or att.extension == "pdf")


def cached_thumbnail(att):
    path = folder() / f"{att.sha256}.thumb.webp"
    return path if path.is_file() and path.stat().st_size else None


def thumbnail(att):
    """A small WebP of the first page of a PDF or an office document, made once with LibreOffice. None if it
    can't be made (no LibreOffice, a damaged file)."""
    if not has_thumbnail(att):
        return None
    done = cached_thumbnail(att)
    if done or not available():
        return done
    # An office document goes through its PDF, which the viewer needs anyway.
    source = convert(att) if att.extension in OFFICE else None
    if att.extension in OFFICE and not source:
        return None
    with open(folder() / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            done = cached_thumbnail(att)
            if done:
                return done
            with tempfile.TemporaryDirectory(prefix="noesis-thumb-") as tmp:
                src = Path(tmp) / "source.pdf"
                if source:
                    shutil.copyfile(source, src)
                else:
                    with att.file.open("rb") as fh, open(src, "wb") as out:
                        shutil.copyfileobj(fh, out)
                cmd = [soffice(), f"-env:UserInstallation=file://{tmp}/profile", "--headless", "--norestore",
                       "--nolockcheck", "--convert-to", "png", "--outdir", tmp, str(src)]
                try:
                    subprocess.run(cmd, cwd=tmp, timeout=TIMEOUT, check=False, capture_output=True,
                                   env={**os.environ, "HOME": tmp})
                except (OSError, subprocess.SubprocessError) as e:
                    log.warning("thumbnail of attachment %s failed: %s", att.pk, e)
                    return None
                made = Path(tmp) / "source.png"
                if not made.is_file() or not made.stat().st_size:
                    log.warning("thumbnail of attachment %s: LibreOffice made no picture", att.pk)
                    return None
                from PIL import Image
                with Image.open(made) as img:
                    img = img.convert("RGB")
                    if img.width > THUMB_WIDTH:
                        img = img.resize((THUMB_WIDTH, round(img.height * THUMB_WIDTH / img.width)), Image.LANCZOS)
                    target = folder() / f"{att.sha256}.thumb.webp"
                    partial = target.with_suffix(".part")
                    img.save(partial, "WEBP", quality=82)
                os.replace(partial, target)
                return target
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


SMALL_WIDTH = 160  # px: the 40 px thumbnails in a list of files, sharp on a phone's dense screen


def image_thumbnail(att, width):
    """A picture made smaller, as WebP, kept under previews/<sha256>.w<width>.webp. The file list shows 40 px
    thumbnails: sending the whole photo (hundreds of KB each) made a ticket with photos slow on a phone."""
    if not (att.is_image and att.file):
        return None
    target = folder() / f"{att.sha256}.w{width}.webp"
    if target.is_file() and target.stat().st_size:
        return target
    from PIL import Image, ImageOps
    try:
        with att.file.open("rb") as fh, Image.open(fh) as img:
            img = ImageOps.exif_transpose(img)
            if getattr(img, "n_frames", 1) > 1:
                img.seek(0)
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
            if img.width > width:
                img = img.resize((width, max(1, round(img.height * width / img.width))), Image.LANCZOS)
            partial = target.with_suffix(".part")
            img.save(partial, "WEBP", quality=80)
        os.replace(partial, target)
        return target
    except (OSError, ValueError) as e:
        log.warning("small picture of attachment %s failed: %s", att.pk, e)
        return None


def _warm(att):
    convert(att)
    thumbnail(att)


def warm(att):
    """Start making the preview and the first-page picture now, so they're ready when someone wants them."""
    if att.is_image:
        threading.Thread(target=lambda: [image_thumbnail(att, w) for w in (SMALL_WIDTH, THUMB_WIDTH)], daemon=True).start()
        return
    if available() and has_thumbnail(att) and not (cached_thumbnail(att) and (att.extension not in OFFICE or cached(att))):
        threading.Thread(target=_warm, args=(att,), daemon=True).start()
