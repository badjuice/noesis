from django.test import TestCase, override_settings

from .models import User


class SetupTests(TestCase):
    def test_first_run_leads_to_setup(self):
        r = self.client.get("/tickets/")
        self.assertRedirects(r, "/setup/", fetch_redirect_response=False)

    def test_setup_creates_admin_then_disappears(self):
        r = self.client.post("/setup/", {"display_name": "Ana", "email": "ana@example.cv", "username": "ana",
                                         "password1": "a-long-pass-2026", "password2": "a-long-pass-2026"})
        self.assertRedirects(r, "/", fetch_redirect_response=False)
        u = User.objects.get()
        self.assertTrue(u.is_superuser)
        self.assertEqual(u.language, "")  # follows the server default until they pick one
        self.assertEqual(self.client.get("/setup/").status_code, 404)

    def test_healthz_is_public(self):
        self.assertEqual(self.client.get("/healthz").status_code, 200)


class LoginTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("tech", password="a-long-pass-2026")

    def test_login_with_username_or_email(self):
        self.user.email = "Tech@Example.cv"
        self.user.save()
        for login in ("tech", "tech@example.cv"):
            c = self.client_class()
            r = c.post("/login/", {"username": login, "password": "a-long-pass-2026"})
            self.assertRedirects(r, "/", fetch_redirect_response=False, msg_prefix=login)
        User.objects.create_user("twin", email="tech@example.cv", password="a-long-pass-2026")
        r = self.client_class().post("/login/", {"username": "tech@example.cv", "password": "a-long-pass-2026"})
        self.assertEqual(r.status_code, 200)  # shared e-mail: use the username instead

    def test_pages_need_login(self):
        for url in ("/", "/tickets/", "/contacts/", "/inventory/", "/preferences/"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertTrue(r["Location"].startswith("/login/"), url)

    @override_settings(LANGUAGE_CODE="pt")
    def test_language_default_then_preference(self):
        self.client.force_login(self.user)
        r = self.client.get("/", HTTP_ACCEPT_LANGUAGE="en")
        self.assertContains(r, "Painel")  # server default wins over the browser
        self.user.language = "en"
        self.user.save()
        self.assertContains(self.client.get("/"), "Dashboard")

    def test_whats_new_lists_current_version(self):
        from django.conf import settings
        self.client.force_login(self.user)
        r = self.client.get("/whats-new/")
        self.assertContains(r, settings.VERSION)
        self.assertContains(r, 'href="/whats-new/"')  # linked from the sidebar version
        self.assertContains(r, "log-added")

    def test_whats_new_notes_use_known_kinds(self):
        from common.whatsnew import KINDS, RELEASES
        for r in RELEASES:
            for kind, pt, en in r["notes"]:
                self.assertIn(kind, KINDS, r["version"])
                self.assertTrue(pt and en, r["version"])

    def test_appearance_saved(self):
        self.client.force_login(self.user)
        r = self.client.post("/preferences/appearance/", {"theme": "logo", "color_mode": "dark"})
        self.assertEqual(r.status_code, 204)
        self.user.refresh_from_db()
        self.assertEqual((self.user.theme, self.user.color_mode), ("logo", "dark"))


class AvatarTests(TestCase):
    """The profile photo is stored as a square, the shape it is shown in."""

    def test_photo_is_stored_square(self):
        import io
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (900, 400), "red").save(buf, "PNG")
        with override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="noesis-test-")):
            user = User.objects.create_user("ana", password="pw-123456", language="en")
            self.client.force_login(user)
            r = self.client.post("/preferences/", {"display_name": "Ana", "language": "en", "theme": "flag", "color_mode": "system",
                                                    "date_format": "dmy", "time_format": "24", "week_start": "mon",
                                                    "avatar": SimpleUploadedFile("my holiday.png", buf.getvalue(), "image/png")})
            self.assertEqual(r.status_code, 302)
            user.refresh_from_db()
            with Image.open(user.avatar.path) as img:
                self.assertEqual((img.size, img.format), ((512, 512), "WEBP"))
            self.assertNotIn("holiday", user.avatar.name)
            page = self.client.get("/preferences/").content.decode()
            self.assertNotIn("holiday", page)
            self.assertIn("data-crop", page)
            # "Remove photo" is a button; the hidden box it ticks clears the photo on save.
            self.assertIn("data-avatar-remove", page)
            self.assertIn('name="avatar-clear"', page)
            r = self.client.post("/preferences/", {"display_name": "Ana", "language": "en", "theme": "flag", "color_mode": "system",
                                                    "date_format": "dmy", "time_format": "24", "week_start": "mon",
                                                    "avatar-clear": "on"})
            self.assertEqual(r.status_code, 302)
            user.refresh_from_db()
            self.assertFalse(user.avatar)

    def test_not_a_picture(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        user = User.objects.create_user("ana", password="pw-123456", language="en")
        self.client.force_login(user)
        r = self.client.post("/preferences/", {"display_name": "Ana", "language": "en", "theme": "flag", "color_mode": "system",
                                                "date_format": "dmy", "time_format": "24", "week_start": "mon",
                                                "avatar": SimpleUploadedFile("x.png", b"not an image", "image/png")})
        self.assertEqual(r.status_code, 200)


class SettingsGroupsTests(TestCase):
    """Preferences: the page it opens on, a new ticket's defaults, how long a login lasts, other devices."""

    def setUp(self):
        self.user = User.objects.create_user("tec", password="pw-12345678", display_name="Rita Gomes")

    def test_login_opens_the_chosen_page_for_the_chosen_time(self):
        self.user.start_page, self.user.session_length = "ticket_list", 0
        self.user.save()
        r = self.client.post("/login/", {"username": "tec", "password": "pw-12345678"})
        self.assertRedirects(r, "/tickets/", fetch_redirect_response=False)
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        self.assertRedirects(self.client.get("/?source=app"), "/tickets/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/").status_code, 200)  # the dashboard is still there

    def test_new_ticket_defaults(self):
        self.user.new_ticket_technician, self.user.new_ticket_priority = "none", "high"
        self.user.save()
        self.client.force_login(self.user)
        form = self.client.get("/tickets/new/").context["form"]
        self.assertIsNone(form.initial["assignee"])
        self.assertEqual(form.initial["priority"], "high")

    def test_log_out_other_devices(self):
        other = self.client_class()
        other.post("/login/", {"username": "tec", "password": "pw-12345678"})
        self.client.post("/login/", {"username": "tec", "password": "pw-12345678"})
        page = self.client.get("/preferences/").content.decode()
        self.assertIn("aparelhos ou navegadores com sessão aberta: 1", page)
        for group in ("#profile", "#appearance", "#tickets", "#security", "#access", "#data"):
            self.assertIn(f'href="{group}"', page)
        self.client.post("/preferences/logout-others/")
        self.assertEqual(other.get("/").status_code, 302)  # sent to log in again
        self.assertEqual(self.client.get("/").status_code, 200)  # this one stays
