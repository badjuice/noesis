import hashlib
import io
import os
import random
import re

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import models
from django.utils.translation import gettext_lazy as _
from PIL import Image, UnidentifiedImageError

# Images we re-encode as WebP on upload (screenshots are mostly PNG; WebP is usually far smaller).
CONVERTIBLE = {"PNG", "JPEG", "BMP", "TIFF"}


class FileTag(models.Model):
    """A label for attached files, on one file or on a group of them, like the signed form's badge but named by
    the user. Each tag keeps its own hue on the colour wheel; a new one gets a hue far from the others, so two
    tags seldom look alike, unless the user picks one."""

    # The signed form's badge is green; new tags keep clear of it as well.
    SIGNED_HUE = 150
    # The swatches offered when choosing a colour by hand.
    SWATCHES = [0, 25, 50, 90, 130, 175, 200, 225, 255, 285, 315, 340]

    name = models.CharField(_("name"), max_length=40, unique=True)
    hue = models.PositiveSmallIntegerField(_("colour"), default=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @classmethod
    def free_hue(cls, taken=None):
        """A hue as far as can be from the tags there are (and the signed form's green), picked at random
        among the nearly-as-far ones, so tags made one after another don't step round the wheel in order."""
        taken = list(cls.objects.values_list("hue", flat=True) if taken is None else taken) + [cls.SIGNED_HUE]
        gap = lambda h: min(min(abs(h - t) % 360, 360 - abs(h - t) % 360) for t in taken)
        scores = {h: gap(h) for h in range(0, 360, 5)}
        best = max(scores.values())
        return random.choice([h for h, g in scores.items() if g >= best * 0.8])

    @classmethod
    def named(cls, name, hue=None):
        """The tag with this name (in any case), made if it doesn't exist yet."""
        name = " ".join((name or "").split())[:40]
        if not name:
            return None
        tag = cls.objects.filter(name__iexact=name).first()
        if tag:
            return tag
        if hue is None or not 0 <= hue < 360:
            hue = cls.free_hue()
        return cls.objects.create(name=name, hue=hue)


class FileGroup(models.Model):
    """Files attached together, as one: the pages of a scan, the photos of one fault. Its files are numbered
    "file 2 of 3" in the order they came; a tag on the group stands for all of them. It can have a name
    ("Photos of the fuser"); without one it is shown as "Group of 3 files"."""

    name = models.CharField(max_length=120, blank=True)
    ticket = models.ForeignKey("tickets.Ticket", null=True, blank=True, on_delete=models.CASCADE, related_name="file_groups")
    tag = models.ForeignKey(FileTag, null=True, blank=True, on_delete=models.SET_NULL, related_name="groups")
    created_at = models.DateTimeField(auto_now_add=True)
    order = models.IntegerField(default=0)  # its place among the ticket's files (see Attachment.order)

    class Meta:
        ordering = ["order", "-created_at"]


# Shown as text on hover even when the browser gave them another type.
TEXT_EXTENSIONS = {"txt", "md", "log", "csv", "json", "xml", "ini", "cfg", "conf", "yml", "yaml", "reg", "bat", "ps1", "sh"}


class Attachment(models.Model):
    """A file uploaded into a Markdown field, a ticket, a piece of equipment or an article.

    The bytes live on disk under MEDIA_ROOT/attachments/<hash>; identical files are stored once.
    """

    KINDS = [("file", _("File")), ("signed_form", _("Signed form"))]

    file = models.FileField(upload_to="attachments/")
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64, db_index=True)
    is_image = models.BooleanField(default=False)
    kind = models.CharField(max_length=20, choices=KINDS, default="file")
    ticket = models.ForeignKey("tickets.Ticket", null=True, blank=True, on_delete=models.CASCADE, related_name="attachments")
    equipment = models.ForeignKey("inventory.Equipment", null=True, blank=True, on_delete=models.CASCADE, related_name="attachments")
    article = models.ForeignKey("knowledge.Article", null=True, blank=True, on_delete=models.CASCADE, related_name="attachments")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    group = models.ForeignKey(FileGroup, null=True, blank=True, on_delete=models.SET_NULL, related_name="files")
    position = models.PositiveSmallIntegerField(default=0)  # its place in the group, from 1
    tag = models.ForeignKey(FileTag, null=True, blank=True, on_delete=models.SET_NULL, related_name="files")
    # The name shown, if the user gave it another one; original_name stays as it came (shown under "More info").
    display_name = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    # Its place among the ticket's files and groups, smallest first: the user can move them; new ones go on top.
    order = models.IntegerField(default=0)
    # What the file says about itself, read on upload: picture size, camera and date taken, PDF pages… (file_meta)
    meta = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.original_name

    @property
    def url(self):
        return f"/files/a/{self.pk}/{self.original_name}"

    @property
    def name(self):
        """The name shown: the one the user gave it, or the original."""
        return self.display_name or self.original_name

    @property
    def stem(self):
        return os.path.splitext(self.name)[0]

    @property
    def original_extension(self):
        return os.path.splitext(self.original_name)[1]

    def rename(self, stem):
        """Give the file another name; the extension stays. An empty name, or the original one, goes back to it."""
        stem = " ".join((stem or "").split()).strip(" .")[:200]
        new = f"{stem}{self.original_extension}" if stem else ""
        self.display_name = "" if new == self.original_name else new

    @property
    def shown_tag(self):
        """Its own tag, or its group's."""
        return self.tag or (self.group.tag if self.group_id else None)

    @property
    def extension(self):
        return os.path.splitext(self.original_name)[1].lstrip(".").lower()

    @property
    def is_office(self):
        """A Word, Excel or PowerPoint file (or the like), shown in the app as a PDF made from it."""
        from . import previews
        return self.extension in previews.OFFICE

    @property
    def preview_url(self):
        return f"/files/a/{self.pk}/preview/" if self.is_office else ""

    @property
    def thumb_url(self):
        """A picture of the first page (PDF and office documents), shown on hover (common/previews.py)."""
        from . import previews
        if self.is_image:
            return f"/files/a/{self.pk}/thumb/"
        return f"/files/a/{self.pk}/thumb/" if previews.has_thumbnail(self) and previews.available() else ""

    @property
    def small_url(self):
        """The 160 px picture for lists of files (a photo only)."""
        return f"/files/a/{self.pk}/thumb/?w=s" if self.is_image else ""

    @property
    def is_text(self):
        """Plain text: its first lines are shown on hover."""
        return self.content_type.startswith("text/") or self.extension in TEXT_EXTENSIONS

    @classmethod
    def from_upload(cls, upload, user, **owner):
        """Store an uploaded file: convert images to WebP, de-duplicate by hash."""
        data = upload.read()
        original = data  # before a picture is re-encoded: its camera details are read from this
        name = os.path.basename(upload.name) or "file"
        content_type = upload.content_type or "application/octet-stream"
        is_image = False
        try:
            img = Image.open(io.BytesIO(data))
            fmt = img.format
            is_image = True
            if fmt in CONVERTIBLE:
                img.load()
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
                out = io.BytesIO()
                img.save(out, "WEBP", quality=settings.IMAGE_WEBP_QUALITY, method=6)
                if out.tell() < len(data):
                    data = out.getvalue()
                    name = os.path.splitext(name)[0] + ".webp"
                    content_type = "image/webp"
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            pass

        digest = hashlib.sha256(data).hexdigest()
        att = cls(original_name=name[:255], content_type=content_type, size=len(data), sha256=digest,
                  is_image=is_image, uploaded_by=user, meta=file_meta(original, content_type), **owner)
        if name != os.path.basename(upload.name):  # a picture made WebP: keep the name it came with
            att.meta["uploaded_as"] = os.path.basename(upload.name)[:255]
        existing = cls.objects.filter(sha256=digest).exclude(file="").first()
        if existing:
            att.file.name = existing.file.name
        else:
            ext = os.path.splitext(name)[1].lower()[:10]
            att.file.save(f"{digest[:2]}/{digest}{ext}", ContentFile(data), save=False)
        att.save()
        return att


# EXIF tags kept from pictures (the WebP copy drops them): when it was taken and with what.
EXIF_KEPT = {0x9003: "taken", 0x010F: "camera_make", 0x0110: "camera_model", 0x0131: "software"}


def _pdf_text(data, at, limit=200):
    """A PDF literal string that starts at `at` (just after its "("): escapes undone, nested brackets kept."""
    out, depth, i = bytearray(), 0, at
    while i < len(data) and len(out) < limit:
        c = data[i]
        if c == 0x5C and i + 1 < len(data):  # backslash
            nxt = data[i + 1]
            out.append({0x6E: 10, 0x72: 13, 0x74: 9}.get(nxt, nxt))
            i += 2
            continue
        if c == 0x28:
            depth += 1
        elif c == 0x29:
            if depth == 0:
                break
            depth -= 1
        out.append(c)
        i += 1
    raw = bytes(out)
    if raw[:2] == b"\xfe\xff":
        return raw[2:].decode("utf-16-be", "replace").strip()
    return raw.decode("latin-1").strip()


def file_meta(data, content_type=""):
    """What a file says about itself, for the viewer's "More info": a picture's size, format and camera details,
    a PDF's pages and the program that made it. Small and best-effort: anything unreadable is left out."""
    meta = {}
    try:
        img = Image.open(io.BytesIO(data))
        meta.update(width=img.width, height=img.height, format=img.format or "")
        if getattr(img, "n_frames", 1) > 1:
            meta["frames"] = img.n_frames
        exif = img.getexif()
        merged = {**exif, **exif.get_ifd(0x8769)}
        for tag, key in EXIF_KEPT.items():
            value = merged.get(tag)
            if isinstance(value, str) and value.strip("\x00 "):
                meta[key] = value.strip("\x00 ")[:80]
        return meta
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError, SyntaxError):
        pass
    if data[:5] == b"%PDF-":
        meta["pages"] = len(re.findall(rb"/Type\s*/Page(?![s\w])", data)) or None
        for key, field in (("creator", rb"/Creator\s*\("), ("producer", rb"/Producer\s*\("), ("title", rb"/Title\s*\(")):
            m = re.search(field, data)
            if m:
                meta[key] = _pdf_text(data, m.end())
        m = re.search(rb"/CreationDate\s*\(D:(\d{8,14})", data)
        if m:
            meta["created"] = m.group(1).decode()
        meta = {k: v for k, v in meta.items() if v}
    return meta
