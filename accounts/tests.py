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
