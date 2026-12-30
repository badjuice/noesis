from datetime import timedelta

from django.utils import timezone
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


class PeopleTests(TestCase):
    """Preferences → Technicians (superusers only), and view-only access."""

    def setUp(self):
        self.admin = User.objects.create_user("admin", password="x-pass-12345", display_name="Ana Lopes", is_superuser=True, is_staff=True)
        self.other = User.objects.create_user("rui", password="x-pass-12345", display_name="Rui Tavares")

    def test_only_superusers_see_and_manage(self):
        self.client.force_login(self.other)
        self.assertNotIn('id="people"', self.client.get("/preferences/").content.decode())
        self.assertEqual(self.client.post(f"/preferences/people/{self.admin.pk}/", {"active": "on"}).status_code, 404)
        self.client.force_login(self.admin)
        page = self.client.get("/preferences/").content.decode()
        self.assertIn('id="people"', page)
        self.assertIn("Rui Tavares", page)

    def test_change_access_password_and_off(self):
        self.client.force_login(self.admin)
        self.client.post(f"/preferences/people/{self.other.pk}/", {"active": "on", "add": "on", "delete": "on"})
        self.other.refresh_from_db()
        self.assertEqual((self.other.can_add, self.other.can_change, self.other.can_delete), (True, False, True))
        self.assertTrue(self.other.is_active)
        page = self.client.get("/preferences/").content.decode()
        self.assertIn("Não altera", page)  # its badge
        self.assertIn("badge-admin", page)
        self.client.post(f"/preferences/people/{self.other.pk}/", {"password": "nova-senha-2027x"})
        self.other.refresh_from_db()
        self.assertFalse(self.other.is_active)
        self.assertTrue(self.other.check_password("nova-senha-2027x"))
        self.assertFalse(self.other.can_add)
        self.client.post(f"/preferences/people/{self.admin.pk}/", {})  # not oneself
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active and self.admin.has_all)

    def test_add_a_technician(self):
        self.client.force_login(self.admin)
        r = self.client.post("/preferences/people/", {"display_name": "Rita Gomes", "username": "rita", "password1": "um-teste-2027x",
                                                       "password2": "um-teste-2027x", "email": "rita@example.org", "may_add": "on"})
        self.assertEqual(r.status_code, 302)
        rita = User.objects.get(username="rita")
        self.assertEqual((rita.can_add, rita.can_change, rita.can_delete, rita.is_superuser), (True, False, False, False))
        self.assertEqual(rita.email, "rita@example.org")
        self.assertIn("rita@example.org", self.client.get("/preferences/").content.decode())
        self.assertTrue(rita.check_password("um-teste-2027x"))

    def test_view_only(self):
        from tickets.models import Ticket
        from django.utils import timezone
        Ticket.objects.create(number=1, title="Uma avaria", req_name="Alguém", category="fault", opened_at=timezone.now())
        self.other.may_add = self.other.may_change = self.other.may_delete = False
        self.other.save()
        self.client.force_login(self.other)
        page = self.client.get("/tickets/1/").content.decode()
        self.assertIn("Uma avaria", page)
        self.assertNotIn('/tickets/1/log/"', page)
        self.assertNotIn('href="/tickets/new/"', page)
        self.client.post("/tickets/1/log/", {"text": "Não devia ficar"})
        self.assertFalse(Ticket.objects.get(number=1).log.exists())
        self.assertEqual(self.client.get("/tickets/new/").status_code, 302)
        self.client.post("/reminders/", {"text": "Não", "due": "2027-01-01"})
        from reminders.models import Reminder
        self.assertFalse(Reminder.objects.exists())
        self.assertIn("não pode adicionar coisas novas", self.client.get("/").content.decode())
        r = self.client.post("/tickets/1/star/")
        self.assertEqual(r.status_code, 200)  # its own star: fine


class LoginThrottleTests(TestCase):
    """Wrong passwords pause logging in (accounts/throttle.py)."""

    def setUp(self):
        self.user = User.objects.create_user("rui", password="right-pass-2027", display_name="Rui Tavares")

    def test_five_wrong_passwords_pause_even_the_right_one(self):
        for _ in range(5):
            self.assertEqual(self.client.post("/login/", {"username": "rui", "password": "wrong"}).status_code, 200)
        r = self.client.post("/login/", {"username": "rui", "password": "right-pass-2027"})
        self.assertEqual(r.status_code, 429)
        self.assertIn("Demasiadas palavras-passe erradas", r.content.decode())
        from accounts.models import LoginFailure
        LoginFailure.objects.update(at=timezone.now() - timedelta(minutes=16))  # the window passed
        self.assertEqual(self.client.post("/login/", {"username": "rui", "password": "right-pass-2027"}).status_code, 302)
        self.assertFalse(LoginFailure.objects.filter(username="rui").exists())  # cleared on success

    def test_robots_and_headers(self):
        r = self.client.get("/robots.txt")
        self.assertIn("Disallow: /", r.content.decode())
        r = self.client.get("/login/")
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
