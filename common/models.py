import hashlib
import io
import os

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import models
from django.utils.translation import gettext_lazy as _
from PIL import Image, UnidentifiedImageError

# Images we re-encode as WebP on upload (screenshots are mostly PNG; WebP is usually far smaller).
CONVERTIBLE = {"PNG", "JPEG", "BMP", "TIFF"}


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

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.original_name

    @property
    def url(self):
        return f"/files/a/{self.pk}/{self.original_name}"

    @classmethod
    def from_upload(cls, upload, user, **owner):
        """Store an uploaded file: convert images to WebP, de-duplicate by hash."""
        data = upload.read()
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
                  is_image=is_image, uploaded_by=user, **owner)
        existing = cls.objects.filter(sha256=digest).exclude(file="").first()
        if existing:
            att.file.name = existing.file.name
        else:
            ext = os.path.splitext(name)[1].lower()[:10]
            att.file.save(f"{digest[:2]}/{digest}{ext}", ContentFile(data), save=False)
        att.save()
        return att
