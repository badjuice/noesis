import io
import re
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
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


class ViewerServingTests(TestCase):
    """Files the viewer can show come inline (and may sit in a frame of the app); ?download=1 saves them."""

    def setUp(self):
        self.user = User.objects.create_user("tech")
        self.client.force_login(self.user)

    def get(self, name, data, ctype, query=""):
        a = Attachment.from_upload(SimpleUploadedFile(name, data, ctype), self.user)
        return self.client.get(a.url + query)

    def test_pdf_opens_inline_in_a_frame_of_the_app(self):
        r = self.get("scan.pdf", b"%PDF-1.4 x", "application/pdf")
        self.assertTrue(r["Content-Disposition"].startswith("inline"))
        self.assertEqual(r["X-Frame-Options"], "SAMEORIGIN")

    def test_download_asks_to_save(self):
        r = self.get("scan.pdf", b"%PDF-1.4 y", "application/pdf", "?download=1")
        self.assertTrue(r["Content-Disposition"].startswith("attachment"))

    def test_text_and_video_inline_html_and_svg_never(self):
        self.assertTrue(self.get("notes.txt", b"hi", "text/plain")["Content-Disposition"].startswith("inline"))
        self.assertTrue(self.get("clip.mp4", b"\0\0", "video/mp4")["Content-Disposition"].startswith("inline"))
        self.assertTrue(self.get("page.html", b"<b>x</b>", "text/html")["Content-Disposition"].startswith("attachment"))
        self.assertTrue(self.get("pic.svg", b"<svg/>", "image/svg+xml")["Content-Disposition"].startswith("attachment"))


class MarkdownTests(TestCase):
    def test_ticket_mentions_become_links(self):
        from tickets.models import Ticket

        Ticket.objects.create(number=12, title='Printer "HP" jams', req_name="X")
        html = render("see #T-0012 and #T-0099")
        self.assertIn('<a class="ref ref-ticket" href="/tickets/12/" title="Printer \'HP\' jams"', html)
        self.assertIn("and #T-0099</p>", html)  # no such ticket: plain text
        self.assertNotIn("<h1", render("#T-0099"))

    def test_checklists(self):
        html = render("- [ ] call supplier\n- [x] order toner\n- plain")
        self.assertIn('<li class="task"><span class="task-box" data-task="0"><span class="sr-only">', html)
        self.assertIn('<span class="task-box task-done" data-task="1">', html)
        self.assertIn("<li>plain</li>", html)
        # Classes typed by people are not kept.
        self.assertNotIn("evil", render('<span class="evil">x</span>'))

    def test_scripts_are_removed(self):
        html = render('<script>alert(1)</script> [x](javascript:alert(1)) <img src=x onerror=alert(1)>')
        self.assertNotIn("<script", html)
        self.assertNotIn("javascript:", html)
        self.assertNotIn("onerror", html)


class RicherMarkdownTests(TestCase):
    def test_headings_rules_and_strikethrough(self):
        html = render("# One\n## Two\n### Three\nText before\n---\nafter ~~gone~~ and ~not~ this")
        for tag in ("<h1>One</h1>", "<h2>Two</h2>", "<h3>Three</h3>", "<p>Text before</p>\n<hr", "<del>gone</del>", "~not~"):
            self.assertIn(tag, html)
        self.assertIn("<hr", render("***"))

    def test_windows_line_endings(self):
        # Browsers send text boxes with \r\n: a line under text is still a rule, not a heading.
        self.assertIn("<hr", render("Text before\r\n---\r\nafter"))

    def test_a_list_right_under_text(self):
        html = render("Steps:\n- one\n- two")
        self.assertIn("<p>Steps:</p>", html)
        self.assertIn("<li>one</li>", html)

    def test_code_blocks_keep_the_language_and_get_colors(self):
        html = render("```python\ndef hello():\n    return 1  # one\n```")
        self.assertIn('<pre data-lang="python"><code>', html)
        self.assertIn('<span class="k">def</span>', html)
        plain = render("```\n<b>x</b> -- y\n```")
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", plain)  # shown, not run
        self.assertNotIn("data-lang", plain)
        self.assertNotIn("<script", render("```nolanguage\n<script>alert(1)</script>\n```"))

    def test_references_are_badges(self):
        from knowledge.models import Article
        from tickets.models import Ticket

        Ticket.objects.create(number=7, title="Printer", req_name="X")
        user = User.objects.create_user("writer", password="x-pass-12345")
        art = Article.objects.create(title="Toner", body="-", created_by=user, updated_by=user)
        html = render(f"#T-0007 and [the guide](/kb/{art.pk}/) and [a site](https://example.com)")
        self.assertIn('class="ref ref-ticket"', html)
        self.assertIn('class="ref ref-article"', html)
        self.assertEqual(html.count('class="ref'), 2)


class ChecklistToggleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("tech", password="x-pass-12345")
        self.client.force_login(self.user)

    def toggle(self, target, index, done):
        return self.client.post("/files/task/", {"target": target, "index": index, "done": "1" if done else "0"})

    def test_set_task_counts_like_the_page(self):
        from .markdown import set_task

        text = "- [ ] one\n```\n- [ ] in code\n```\n> - [x] quoted\n1. [ ] numbered\n- [ ]\n- [ ]   spaced"
        html = render(text)
        # The numbered line joins the quoted item above it: no box, and the boxes keep their own line numbers.
        self.assertEqual([int(n) for n in __import__("re").findall(r'data-task="([0-9]+)"', html)], [0, 1, 3])
        self.assertNotIn("\ue000", html)
        self.assertIn("1. [x] numbered", set_task(text, 2, True))
        self.assertIn("> - [ ] quoted", set_task(text, 1, False))
        self.assertIn("- [x]   spaced", set_task(text, 3, True))
        self.assertIn("```\n- [ ] in code", set_task(text, 0, True))
        self.assertIsNone(set_task(text, 4, True))
        self.assertEqual(set_task("a\r\n- [ ] b\r\n", 0, True), "a\r\n- [x] b\r\n")

    def test_open_ticket_log_and_description(self):
        from tickets.models import Ticket, WorkLogEntry

        t = Ticket.objects.create(number=1, title="x", req_name="y", description="- [ ] a\n- [ ] b")
        e = WorkLogEntry.objects.create(ticket=t, text="- [x] done")
        self.assertEqual(self.toggle("description:1", 1, True).status_code, 200)
        self.assertEqual(self.toggle(f"log:{e.pk}", 0, False).status_code, 200)
        t.refresh_from_db(), e.refresh_from_db()
        self.assertEqual((t.description, e.text, e.history), ("- [ ] a\n- [x] b", "- [ ] done", []))
        self.assertEqual(self.toggle("description:1", 5, True).status_code, 409)
        self.assertContains(self.client.get(t.get_absolute_url()), 'data-tasks="description:1"')

    def test_closed_ticket_stays_as_it_is(self):
        from django.utils import timezone

        from tickets.models import Ticket

        t = Ticket.objects.create(number=2, title="x", req_name="y", description="- [ ] a", status="solved", closed_at=timezone.now())
        self.assertEqual(self.toggle("description:2", 0, True).status_code, 403)
        t.refresh_from_db()
        self.assertEqual(t.description, "- [ ] a")
        self.assertNotContains(self.client.get(t.get_absolute_url()), "data-tasks=")

    def test_article_history_and_private_reminders(self):
        from django.utils import timezone

        from knowledge.models import Article
        from reminders.models import Reminder

        a = Article.objects.create(title="x", body="- [ ] step")
        self.toggle(f"article:{a.pk}", 0, True)
        a.refresh_from_db()
        self.assertEqual((a.body, a.revisions.first().body, a.updated_by), ("- [x] step", "- [x] step", self.user))
        theirs = Reminder.objects.create(owner=User.objects.create_user("other"), text="- [ ] x", due_at=timezone.now())
        self.assertEqual(self.toggle(f"reminder:{theirs.pk}", 0, True).status_code, 404)
        self.assertEqual(self.toggle("nothing:1", 0, True).status_code, 400)


class SearchTests(TestCase):
    def setUp(self):
        from contacts.models import Collaborator
        from inventory.models import Equipment
        from knowledge.models import Article
        from tickets.models import Ticket

        self.user = User.objects.create_user("tech", password="x-pass-12345")
        self.client.force_login(self.user)
        self.ticket = Ticket.objects.create(number=3, title="Impressora Kyocera encrava", req_name="Rui", category="fault",
                                            opened_at=timezone.now())
        Article.objects.create(title="Kyocera: papel A3", body="Abrir a gaveta.", created_by=self.user, updated_by=self.user)
        Collaborator.objects.create(name="Carla Kyocera-Fortes", department="Urbanismo")
        Collaborator.objects.create(name="Old Kyocera contact", archived=True)
        Equipment.objects.create(kind="printer", brand="Kyocera", model="TASKalfa 3253ci", asset_code="CMS-0203")

    def test_finds_every_kind(self):
        page = self.client.get("/search/", {"q": "kyocera"})
        self.assertEqual(page.status_code, 200)
        self.assertEqual([g["key"] for g in page.context["groups"]], ["tickets", "articles", "contacts", "devices"])
        self.assertEqual(page.context["total"], 4)  # the archived contact is left out
        html = page.content.decode()
        for text in ("T-0003", "Kyocera: papel A3", "Carla Kyocera-Fortes", "CMS-0203"):
            self.assertIn(text, html)
        self.assertNotIn("Old Kyocera contact", html)

    def test_dropdown_is_a_fragment(self):
        page = self.client.get("/search/", {"q": "kyocera"}, HTTP_HX_REQUEST="true")
        self.assertTemplateUsed(page, "common/_search_pop.html")
        self.assertNotContains(page, "<html")
        self.assertContains(page, 'href="/search/?q=kyocera"')

    def test_ticket_code_opens_the_ticket(self):
        for q in ("T-0003", "t-3", "#3"):
            self.assertRedirects(self.client.get("/search/", {"q": q}), self.ticket.get_absolute_url())
        # In the dropdown the ticket is listed instead, and an unknown code just finds nothing.
        self.assertEqual(self.client.get("/search/", {"q": "T-0003"}, HTTP_HX_REQUEST="true").status_code, 200)
        self.assertEqual(self.client.get("/search/", {"q": "T-0999"}).context["total"], 0)

    def test_more_links_to_the_filtered_list(self):
        from tickets.models import Ticket

        for n in range(10, 20):
            Ticket.objects.create(number=n, title=f"Kyocera {n}", req_name="Rui", category="fault", opened_at=timezone.now())
        tickets = self.client.get("/search/", {"q": "kyocera"}).context["groups"][0]
        self.assertEqual((tickets["total"], len(tickets["items"]), tickets["more"]), (11, 8, True))
        self.assertEqual(tickets["list_url"], "/tickets/?q=kyocera")

    def test_finds_devices_by_alias(self):
        from inventory.models import Equipment

        Equipment.objects.create(kind="laptop", brand="Acme", model="Book 14", alias="Portátil do auditório")
        page = self.client.get("/search/", {"q": "auditório"})
        self.assertContains(page, "Portátil do auditório")
        self.assertContains(page, '<span class="make-brand">Acme</span><span class="make-model">Book 14</span>')  # under the alias

    def test_empty_query(self):
        page = self.client.get("/search/")
        self.assertEqual(page.context["groups"], [])
        self.assertNotContains(page, "Nothing found")


class CsrfFailureTests(TestCase):
    """A stale form gets a "page expired" page, not Django's bare 403."""

    def setUp(self):
        self.c = self.client_class(enforce_csrf_checks=True)
        self.user = User.objects.create_user("ana", password="pw-123456")

    def test_expired_form_shows_friendly_page(self):
        self.c.force_login(self.user)
        r = self.c.post("/preferences/", {"x": "1"}, HTTP_REFERER="http://testserver/preferences/")
        self.assertEqual(r.status_code, 403)
        self.assertTemplateUsed(r, "403_csrf.html")
        self.assertContains(r, 'href="http://testserver/preferences/"', status_code=403)

    def test_foreign_referer_is_not_offered(self):
        self.c.force_login(self.user)
        r = self.c.post("/preferences/", {}, HTTP_REFERER="https://evil.example/x")
        self.assertContains(r, 'href="/preferences/"', status_code=403)
        self.assertNotContains(r, "evil.example", status_code=403)

    def test_login_resent_while_signed_in_goes_on(self):
        self.c.force_login(self.user)
        r = self.c.post("/login/", {"username": "ana", "password": "pw-123456", "next": "/tickets/"})
        self.assertRedirects(r, "/tickets/", fetch_redirect_response=False)
        r = self.c.post("/login/", {"next": "https://evil.example/"})
        self.assertRedirects(r, "/", fetch_redirect_response=False)

    def test_stale_login_when_signed_out(self):
        r = self.c.post("/login/", {"username": "ana", "password": "pw-123456"})
        self.assertContains(r, 'href="/login/"', status_code=403)

    def test_htmx_action_reloads_the_page(self):
        self.c.force_login(self.user)
        r = self.c.post("/preferences/appearance/", {}, HTTP_HX_REQUEST="true")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r["HX-Refresh"], "true")

    def test_valid_token_still_works(self):
        self.c.get("/login/")
        token = self.c.cookies["noesis_csrftoken"].value
        r = self.c.post("/login/", {"username": "ana", "password": "pw-123456", "csrfmiddlewaretoken": token})
        self.assertEqual(r.status_code, 302)


class LookTests(TestCase):
    """Icons and colors that say what things are (DESIGN.md, "What a thing is")."""

    def test_initials(self):
        from .templatetags.noesis import initials
        self.assertEqual(initials("Ana Maria Lopes"), "AL")
        self.assertEqual(initials("joão"), "J")
        self.assertEqual(initials("  "), "?")
        self.assertEqual(initials("Dr. (Rui) Monteiro"), "DM")

    def test_avatar_hue_is_stable(self):
        from .templatetags.noesis import avatar_hue
        self.assertEqual(avatar_hue("Ana Lopes"), avatar_hue(" ana lopes "))
        self.assertRegex(avatar_hue("Rui Monteiro"), r"^av-[0-7]$")
        self.assertGreater(len({avatar_hue(n) for n in ["Ana", "Rui", "Marta Silva", "João Tavares", "Lina", "Pedro Gomes"]}), 2)

    def test_every_choice_has_a_drawn_icon(self):
        from inventory.models import KINDS
        from tickets.models import CATEGORIES, PRIORITIES
        from .templatetags.noesis import category_icon, kind_icon, priority_icon
        from django.template.loader import render_to_string
        for names, fn in ((KINDS, kind_icon), (CATEGORIES, category_icon), (PRIORITIES, priority_icon)):
            for value, _label in names:
                svg = render_to_string("components/icon.html", {"name": fn(value), "cls": ""})
                self.assertRegex(svg, r"<(path|rect|circle)", f"no icon drawn for {value}")


class FormatTests(TestCase):
    """Dates and times in each technician's format (Preferences → Date and time)."""

    def test_formats_follow_the_preference(self):
        from datetime import datetime, time
        from django.utils import translation
        from . import formats
        user = User.objects.create_user("ana", password="pw-123456")
        when = timezone.make_aware(datetime(2026, 12, 21, 14, 5))
        with translation.override("en"):
            formats.activate(user)
            self.assertEqual(formats.date(when, "num"), "21/12/2026")
            self.assertEqual(formats.datetime(when), "21 Dec 2026, 14:05")
            user.date_format, user.time_format = "mdy", "12"
            formats.activate(user)
            self.assertEqual(formats.date(when, "num"), "12/21/2026")
            self.assertEqual(formats.time(time(14, 5)), "2:05 PM")
            user.date_format = "ymd"
            formats.activate(user)
            self.assertEqual(formats.date(when), "2026-12-21")
            self.assertEqual(formats.picker()["date"], "Y-m-d")
            formats.activate(None)

    def test_preferences_save_the_formats(self):
        user = User.objects.create_user("ana", password="pw-123456", language="en")
        self.client.force_login(user)
        r = self.client.post("/preferences/", {"display_name": "Ana", "language": "en", "theme": "flag",
                                                "color_mode": "system", "date_format": "ymd", "time_format": "12",
                                                "week_start": "sun"})
        self.assertEqual(r.status_code, 302)
        user.refresh_from_db()
        self.assertEqual((user.date_format, user.time_format, user.week_start), ("ymd", "12", "sun"))
        r = self.client.get("/")
        self.assertContains(r, 'data-date-format="Y-m-d"')
        self.assertContains(r, 'data-week-start="0"')


class IconSelectTests(TestCase):
    def test_mark_follows_the_chosen_option(self):
        from django.template import Context, Template
        html = Template('{% load noesis %}{% iconselect "priority" %}<select name="p"><option value="low">Low</option>'
                        '<option value="high" selected>High</option></select>{% endiconselect %}').render(Context())
        self.assertIn('data-icon-select', html)
        self.assertRegex(html, r'<span data-v="high"><span class="prio prio-high">')
        self.assertRegex(html, r'<span data-v="low" hidden>')
        self.assertIn('<select name="p">', html)


class ErrorPageTests(TestCase):
    def test_not_found_has_a_way_home(self):
        user = User.objects.create_user("tech", password="x-pass-12345")
        self.client.force_login(user)
        with self.settings(DEBUG=False):
            page = self.client.get("/no/such/page/")
        self.assertEqual(page.status_code, 404)
        self.assertTemplateUsed(page, "404.html")
        self.assertContains(page, 'href="/"', status_code=404)

    def test_server_error_page_renders_without_a_request(self):
        from django.template import loader

        html = loader.get_template("500.html").render()
        self.assertIn('href="/"', html)
        self.assertIn("500", html)
        for name in ("400.html", "403.html"):
            self.assertIn('href="/"', loader.render_to_string(name))


class ShortcutTests(TestCase):
    def test_every_page_has_the_shortcut_list_and_hints(self):
        user = User.objects.create_user("tech", password="x-pass-12345")
        self.client.force_login(user)
        page = self.client.get("/kb/new/")
        self.assertContains(page, "data-shortcuts")
        self.assertContains(page, 'data-keys="N"')  # New ticket
        self.assertNotContains(page, 'data-keys="G A"')  # no hints on the menu links
        self.assertContains(page, 'data-keys="Mod+B"')  # the editor's toolbar
        self.assertNotContains(page, "(Ctrl+B)")  # the keys are drawn by the hint, not written in the label


class FieldIconTests(TestCase):
    def test_forms_and_pages_put_an_icon_by_each_field(self):
        from common.templatetags.noesis import field_icon

        self.assertEqual((field_icon("req_phone"), field_icon("eq_model"), field_icon("save_contact")), ("phone", "cpu", ""))
        user = User.objects.create_user("tech", password="x-pass-12345")
        self.client.force_login(user)
        for url in ("/tickets/new/", "/contacts/new/", "/inventory/new/"):
            self.assertContains(self.client.get(url), 'class="label-icon"')


class ListLayoutTests(TestCase):
    def test_lists_keep_their_search_and_headings_in_view(self):
        from inventory.models import Equipment

        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))
        Equipment.objects.create(kind="printer", brand="Acme", model="Laser 1")
        for url in ("/contacts/", "/inventory/"):
            page = self.client.get(url)
            self.assertContains(page, "list-tools")
            self.assertContains(page, "list-card")
        self.assertContains(self.client.get("/tickets/"), "list-card")
        self.assertContains(self.client.get("/inventory/"), 'class="badge badge-kind kind-printer"')


class CardViewTests(TestCase):
    def setUp(self):
        from contacts.models import Collaborator
        from inventory.models import Equipment

        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))
        Collaborator.objects.create(name="Ana Lopes", role="Secretária")
        Equipment.objects.create(kind="laptop", brand="Acme", model="Book 14")

    def test_each_list_switches_to_cards_and_remembers(self):
        for url in ("/contacts/", "/inventory/", "/tickets/"):
            self.assertNotContains(self.client.get(url), 'class="card-grid"')
            self.assertContains(self.client.get(url + "?view=cards"), 'class="card-grid"')
            self.assertContains(self.client.get(url), 'class="card-grid"')  # remembered
            self.assertContains(self.client.get(url, HTTP_HX_REQUEST="true"), 'class="card-grid"')
            self.assertNotContains(self.client.get(url + "?view=list"), 'class="card-grid"')

    def test_cards_show_the_details(self):
        self.assertContains(self.client.get("/contacts/?view=cards"), "Ana Lopes")
        page = self.client.get("/inventory/?view=cards")
        self.assertContains(page, "Book 14")
        self.assertContains(page, "badge-kind kind-laptop")

    def test_language_choice_has_flags(self):
        page = self.client.get("/preferences/")
        self.assertContains(page, 'class="flag"', count=2)


class ListSortTests(TestCase):
    def setUp(self):
        from contacts.models import Collaborator
        from inventory.models import Equipment

        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))
        for name in ("Rui", "Élio", "Ana"):
            Collaborator.objects.create(name=name)
        Equipment.objects.create(kind="printer", brand="Zeta", model="P1")
        Equipment.objects.create(kind="laptop", brand="Acme", model="Book 14")

    def order(self, page, *names):
        text = page.content.decode()
        spots = [text.index(n) for n in names]
        self.assertEqual(spots, sorted(spots), names)

    def test_contacts_sort_both_ways_without_minding_accents(self):
        self.order(self.client.get("/contacts/?view=cards&sort=name"), "Ana", "Élio", "Rui")
        self.order(self.client.get("/contacts/?view=cards&sort=-name"), "Rui", "Élio", "Ana")

    def test_the_sort_is_remembered(self):
        self.client.get("/contacts/?sort=-name")
        page = self.client.get("/contacts/?view=cards")
        self.order(page, "Rui", "Élio", "Ana")
        self.assertContains(page, 'id="sort-by"')
        self.assertContains(page, 'value="-name"')

    def test_inventory_sorts(self):
        self.order(self.client.get("/inventory/?view=cards&sort=make"), "Book 14", "P1")
        self.order(self.client.get("/inventory/?view=cards&sort=-make"), "P1", "Book 14")

    def test_an_unknown_sort_falls_back(self):
        self.assertEqual(self.client.get("/inventory/?sort=nope").status_code, 200)
        self.assertEqual(self.client.get("/tickets/?sort=nope").status_code, 200)

    def test_tickets_offer_the_picker(self):
        page = self.client.get("/tickets/?view=list")
        self.assertContains(page, "data-sort-pick")
        self.assertContains(page, 'value="opened"')


class ViewSwitchTests(TestCase):
    """Switching between list and cards must not move anything: the toolbar is the same in both views, the
    spacing sits on #results (not on the table or grid inside it), and every card has the same rows."""

    def setUp(self):
        from contacts.models import Collaborator
        from inventory.models import Equipment

        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))
        Collaborator.objects.create(name="Ana", role="Secretária", department="Finanças", office="Piso 2")
        Collaborator.objects.create(name="Rui")
        Equipment.objects.create(kind="printer", brand="Zeta", model="P1", asset_code="A-1", location="Sala 1")
        Equipment.objects.create(kind="laptop")

    def form(self, url):
        text = self.client.get(url).content.decode()
        start = text.index("<form", text.index("<main"))
        chunk = text[start:text.index("</form>", start)]
        return re.sub(r'value="(list|cards)" class="sr-only"( checked)?', "", chunk)

    def test_the_toolbar_is_the_same_in_both_views(self):
        for url in ("/tickets/", "/contacts/", "/inventory/"):
            self.assertEqual(self.form(url + "?view=list"), self.form(url + "?view=cards"), url)
            self.assertIn("data-sort-pick", self.form(url + "?view=list"), url)

    def test_the_results_carry_the_spacing(self):
        for url in ("/tickets/", "/contacts/", "/inventory/"):
            for view in ("list", "cards"):
                text = self.client.get(f"{url}?view={view}").content.decode()
                first = re.search(r'<div id="results"[^>]*>\s*<div class="([^"]*)"', text).group(1)
                self.assertNotRegex(first, r"\bm[ty]?-\d", (url, view))

    def test_every_card_has_the_same_rows(self):
        for url in ("/contacts/?view=cards", "/inventory/?view=cards"):
            cards = self.client.get(url).content.decode().split("<article")[1:]
            self.assertEqual(len(cards), 2, url)
            rows = [len(re.findall(r'class="item-(?:line|sub)', c)) for c in cards]
            self.assertEqual(rows[0], rows[1], (url, rows))


class WhatsNewQuoteTests(TestCase):
    def test_the_page_ends_with_the_quote(self):
        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))
        page = self.client.get("/whats-new/")
        self.assertContains(page, "Information wants to be free.")
        self.assertContains(page, "Stewart Brand")


class HintFitTests(TestCase):
    def test_long_hints_have_a_short_one(self):
        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))
        for url, short in (("/tickets/", "Pesquisar tickets…"), ("/contacts/", "Pesquisar contactos…"),
                           ("/inventory/", "Pesquisar equipamentos…"), ("/", "Pesquisar…")):
            self.assertContains(self.client.get(url), f'data-placeholder-short="{short}"')


class SwitchTests(TestCase):
    """Something that is on or off, or one of two sides, is a switch: not two buttons side by side."""

    def setUp(self):
        self.client.force_login(User.objects.create_user("tech", password="x-pass-12345"))

    def test_the_editor_views_are_a_switch(self):
        html = self.client.get("/tickets/new/").content.decode()
        self.assertIn('role="switch" class="switch" data-md-view', html)
        self.assertNotIn("data-md-tab", html)
        self.assertIn('data-switch-to="off"', html)
        self.assertIn('data-switch-to="on"', html)

    def test_settings_and_filters_that_turn_on_and_off(self):
        self.assertContains(self.client.get("/preferences/"), 'role="switch" class="switch', count=2)
        for url in ("/contacts/", "/inventory/"):
            self.assertContains(self.client.get(url), 'role="switch" class="switch" name="archived"')



@override_settings(MEDIA_ROOT=TMP)
class OfficePreviewTests(TestCase):
    """Word, Excel and PowerPoint files show in the viewer as a PDF made by LibreOffice (common/previews.py)."""

    def setUp(self):
        self.user = User.objects.create_user("tech")
        self.client.force_login(self.user)
        self.doc = Attachment.from_upload(SimpleUploadedFile("relatório.docx", b"PK fake docx", "application/octet-stream"), self.user)
        import shutil
        from pathlib import Path
        shutil.rmtree(Path(TMP) / "previews", ignore_errors=True)

    def test_office_files_have_a_preview_others_not(self):
        txt = Attachment.from_upload(SimpleUploadedFile("a.txt", b"x", "text/plain"), self.user)
        self.assertEqual(self.doc.preview_url, f"/files/a/{self.doc.pk}/preview/")
        self.assertEqual(txt.preview_url, "")
        self.assertEqual(self.client.get(f"/files/a/{txt.pk}/preview/").status_code, 404)

    def test_served_as_pdf_once_made(self):
        from pathlib import Path
        from unittest import mock

        from . import previews

        made = Path(TMP) / "made.pdf"
        made.parent.mkdir(parents=True, exist_ok=True)
        made.write_bytes(b"%PDF-1.4 made")
        with mock.patch.object(previews, "convert", return_value=made):
            self.assertEqual(self.client.get(self.doc.preview_url + "?check=1").json(), {"ok": True})
            r = self.client.get(self.doc.preview_url)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(r["Content-Disposition"].startswith("inline"))
        self.assertEqual(r["X-Frame-Options"], "SAMEORIGIN")
        self.assertEqual(b"".join(r.streaming_content), b"%PDF-1.4 made")

    def test_without_libreoffice_the_viewer_is_told(self):
        from unittest import mock

        from . import previews

        with mock.patch.object(previews, "soffice", return_value=None):
            self.assertEqual(self.client.get(self.doc.preview_url + "?check=1").json(), {"ok": False})
            self.assertEqual(self.client.get(self.doc.preview_url).status_code, 404)

    def test_the_converter_is_called_and_its_pdf_kept(self):
        from pathlib import Path
        from unittest import mock

        from . import previews

        def fake_run(cmd, cwd, **kw):
            Path(cwd, "source.pdf").write_bytes(b"%PDF-1.4 converted")
            return mock.Mock(returncode=0)

        with mock.patch.object(previews, "soffice", return_value="/usr/bin/soffice"), \
             mock.patch.object(previews.subprocess, "run", side_effect=fake_run) as run:
            first = previews.convert(self.doc)
            again = previews.convert(self.doc)
        self.assertEqual(run.call_count, 1)  # the second time it's already there
        self.assertEqual(first, again)
        self.assertEqual(first.read_bytes(), b"%PDF-1.4 converted")
        self.assertIn("--convert-to", run.call_args.args[0])

    def test_previews_are_not_served_as_media(self):
        self.assertEqual(self.client.get("/files/previews/x.pdf").status_code, 404)


class AvatarStyleTests(TestCase):
    """People without a photo, in the style chosen in Preferences (common/avatars.py)."""

    def setUp(self):
        from accounts.models import User
        self.user = User.objects.create_user("tec", password="x", display_name="Rita Gomes")
        self.client.force_login(self.user)

    def test_every_style_renders_and_is_stable(self):
        from common import avatars
        for style in avatars.STYLES:
            a, b = avatars.render("Ana Lopes", style, "avatar-sm"), avatars.render("Ana Lopes", style, "avatar-sm")
            self.assertEqual(a, b)  # the same person always looks the same
            self.assertIn('class="avatar avatar-sm', a)
            if style in avatars.GENERATED:
                self.assertIn("<svg", a)
            else:
                self.assertIn(">AL<", a)
        self.assertNotEqual(avatars.pixel("Ana Lopes"), avatars.pixel("Rui Tavares"))

    def test_preference_changes_the_pages(self):
        from contacts.models import Collaborator
        Collaborator.objects.create(name="Ana Lopes")
        self.assertIn(">AL</span>", self.client.get("/contacts/").content.decode())
        self.user.avatar_style = "pixel"
        self.user.save()
        page = self.client.get("/contacts/").content.decode()
        self.assertIn("avatar-art", page)
        self.assertNotIn(">AL</span>", page)
        self.assertContains(self.client.get("/preferences/"), 'name="avatar_style" value="shapes"')


class InstallTests(TestCase):
    """Installing as an app: the manifest and the service worker answer without logging in (common/pwa.py)."""

    def test_manifest_and_worker(self):
        r = self.client.get("/manifest.webmanifest")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/manifest+json")
        data = r.json()
        self.assertEqual(data["display"], "standalone")
        self.assertTrue(any(i["purpose"] == "maskable" for i in data["icons"]))
        sw = self.client.get("/sw.js")
        self.assertEqual(sw.status_code, 200)
        self.assertIn("/offline/", sw.content.decode())
        self.assertEqual(self.client.get("/offline/").status_code, 200)
