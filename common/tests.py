import io
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from accounts.models import User

from .markdown import render
from .models import Attachment

TMP = tempfile.mkdtemp(prefix="noesis-test-")


def png(color="red", size=(400, 300)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


@override_settings(MEDIA_ROOT=TMP)
class AttachmentTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("tech")

    def test_png_becomes_webp_when_smaller(self):
        a = Attachment.from_upload(SimpleUploadedFile("shot.png", png(), "image/png"), self.user)
        self.assertEqual(a.content_type, "image/webp")
        self.assertTrue(a.original_name.endswith(".webp"))
        self.assertTrue(a.is_image)

    def test_identical_files_stored_once(self):
        a = Attachment.from_upload(SimpleUploadedFile("a.png", png("blue")), self.user)
        b = Attachment.from_upload(SimpleUploadedFile("b.png", png("blue")), self.user)
        self.assertNotEqual(a.pk, b.pk)
        self.assertEqual(a.file.name, b.file.name)

    def test_other_files_untouched(self):
        a = Attachment.from_upload(SimpleUploadedFile("notes.txt", b"hello", "text/plain"), self.user)
        self.assertEqual((a.original_name, a.size, a.is_image), ("notes.txt", 5, False))

    def test_files_need_login(self):
        a = Attachment.from_upload(SimpleUploadedFile("notes.txt", b"hello"), self.user)
        self.assertEqual(self.client.get(a.url).status_code, 302)
        self.client.force_login(self.user)
        r = self.client.get(a.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")

    def test_upload_size_limit(self):
        self.client.force_login(self.user)
        with self.settings(UPLOAD_MAX_BYTES=10):
            r = self.client.post("/files/upload/", {"file": SimpleUploadedFile("big.txt", b"x" * 11)})
        self.assertEqual(r.status_code, 413)


class MarkdownTests(TestCase):
    def test_ticket_mentions_become_links(self):
        from tickets.models import Ticket

        Ticket.objects.create(number=12, title='Printer "HP" jams', req_name="X")
        html = render("see #T-0012 and #T-0099")
        self.assertIn('<a href="/tickets/12/" title="Printer \'HP\' jams"', html)
        self.assertIn("and #T-0099</p>", html)  # no such ticket: plain text
        self.assertNotIn("<h1", render("#T-0099"))

    def test_checklists(self):
        html = render("- [ ] call supplier\n- [x] order toner\n- plain")
        self.assertIn('<li class="task"><span class="task-box"><span class="sr-only">', html)
        self.assertIn('<span class="task-box task-done">', html)
        self.assertIn("<li>plain</li>", html)
        # Classes typed by people are not kept.
        self.assertNotIn("evil", render('<span class="evil">x</span>'))

    def test_scripts_are_removed(self):
        html = render('<script>alert(1)</script> [x](javascript:alert(1)) <img src=x onerror=alert(1)>')
        self.assertNotIn("<script", html)
        self.assertNotIn("javascript:", html)
        self.assertNotIn("onerror", html)
