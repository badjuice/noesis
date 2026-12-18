from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from common.models import Attachment
from tickets.models import Ticket, WorkLogEntry

from .models import Article, Tag


def make_ticket(number, **kw):
    kw.setdefault("title", f"Ticket {number}")
    kw.setdefault("req_name", "Someone")
    kw.setdefault("category", "printing")
    return Ticket.objects.create(number=number, opened_at=timezone.now(), **kw)


class Base(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("tech", password="x-pass-12345", display_name="Tech")
        self.client.force_login(self.user)

    def save(self, url=None, **data):
        data.setdefault("title", "Printer prints blank pages")
        data.setdefault("body", "Replace the toner.")
        return self.client.post(url or reverse("article_new"), data)


class TurnIntoArticleTests(Base):
    def setUp(self):
        super().setUp()
        self.t = make_ticket(7, title="HP LaserJet prints blank pages", eq_model="LaserJet M404",
                             description="Pages come out blank.", observations="Keep a spare toner.")
        for i, text in enumerate(["Checked the toner.\nIt was empty.", "Replaced the toner."]):
            WorkLogEntry.objects.create(ticket=self.t, text=text, created_at=timezone.now() + timezone.timedelta(minutes=i))
        WorkLogEntry.objects.create(ticket=self.t, text="Result → **Solved**", is_event=True)

    def test_draft_brings_problem_steps_and_observations(self):
        r = self.client.get(reverse("article_new"), {"ticket": 7})
        form = r.context["form"]
        self.assertEqual(form.initial["title"], "HP LaserJet prints blank pages")
        self.assertEqual(form.initial["category"], "printing")
        self.assertEqual(form.initial["applies_to"], "LaserJet M404")
        body = form.initial["body"]
        self.assertIn("Pages come out blank.", body)
        self.assertIn("1. Checked the toner.\n   It was empty.\n2. Replaced the toner.", body)
        self.assertIn("Keep a spare toner.", body)
        self.assertNotIn("Result", body)  # events written by the app stay out
        self.assertContains(r, "T-0007")

    def test_saving_links_the_ticket(self):
        r = self.save(ticket="7")
        a = Article.objects.get()
        self.assertRedirects(r, a.get_absolute_url())
        self.assertEqual(list(a.tickets.all()), [self.t])
        self.assertEqual((a.created_by, a.updated_by), (self.user, self.user))
        page = self.client.get(self.t.get_absolute_url())
        self.assertContains(page, a.title)

    def test_closed_ticket_can_become_an_article(self):
        self.t.status, self.t.closed_at = "solved", timezone.now()
        self.t.save()
        self.save(ticket="7")
        self.assertEqual(Article.objects.get().tickets.get(), self.t)


class ArticleTests(Base):
    def test_tags_ignore_case_and_repeats(self):
        Tag.objects.create(name="Impressora")
        self.save(tags_text=" impressora,  Toner ,toner, ")
        self.assertEqual(sorted(t.name for t in Article.objects.get().tags.all()), ["Impressora", "Toner"])
        self.assertEqual(Tag.objects.count(), 2)

    def test_too_many_tags(self):
        r = self.save(tags_text=",".join(f"t{i}" for i in range(11)))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Article.objects.exists())

    def test_models_and_sources(self):
        a = Article(applies_to=" LaserJet  M404, laserjet m404 ,,OptiPlex 7010",
                    sources="HP manual — https://support.hp.com/doc.pdf.\nhttps://example.org/x\nBook, page 12\n\n")
        self.assertEqual(a.model_list, ["LaserJet M404", "OptiPlex 7010"])
        self.assertEqual(a.source_list, [
            {"label": "HP manual", "url": "https://support.hp.com/doc.pdf"},
            {"label": "example.org", "url": "https://example.org/x"},
            {"label": "Book, page 12", "url": ""},
        ])

    def test_history_keeps_every_saved_version_and_restores(self):
        self.save(body="First text.")
        a = Article.objects.get()
        url = reverse("article_edit", args=[a.pk])
        self.save(url, body="Second text.")
        self.save(url, body="Second text.")  # nothing changed: no new version
        self.assertEqual([r.body for r in a.revisions.all()], ["Second text.", "First text."])
        first = a.revisions.last()
        page = self.client.get(reverse("article_history", args=[a.pk]), {"rev": first.pk})
        self.assertContains(page, "First text.")
        self.client.post(reverse("article_restore", args=[a.pk, first.pk]))
        a.refresh_from_db()
        self.assertEqual(a.body, "First text.")
        self.assertEqual(a.revisions.count(), 3)

    def test_pasted_files_belong_to_the_article(self):
        t = make_ticket(1)
        mine = Attachment.objects.create(original_name="a.png", content_type="image/png", size=1, sha256="a")
        theirs = Attachment.objects.create(original_name="b.png", content_type="image/png", size=1, sha256="b", ticket=t)
        self.save(body=f"![a]({mine.url}) ![b]({theirs.url})")
        a = Article.objects.get()
        mine.refresh_from_db(), theirs.refresh_from_db()
        self.assertEqual((mine.article, theirs.article, theirs.ticket), (a, None, t))

    def test_list_search_and_tag(self):
        self.save(title="VPN drops", body="Renew the certificate.", tags_text="network")
        self.save(title="Blank pages", body="Toner.", tags_text="printer")
        names = lambda **p: [a.title for a in self.client.get(reverse("article_list"), p).context["articles"]]  # noqa: E731
        self.assertEqual(sorted(names()), ["Blank pages", "VPN drops"])
        self.assertEqual(names(q="certificate"), ["VPN drops"])
        self.assertEqual(names(q="printer"), ["Blank pages"])
        self.assertEqual(names(tag="NETWORK"), ["VPN drops"])

    def test_delete(self):
        self.save()
        a = Article.objects.get()
        self.assertRedirects(self.client.post(reverse("article_delete", args=[a.pk])), reverse("article_list"))
        self.assertFalse(Article.objects.exists())

    def test_pages_render(self):
        self.assertContains(self.client.get(reverse("article_list")), reverse("article_new"))  # empty state
        self.save(tags_text="x", sources="https://example.org")
        a = Article.objects.get()
        for url in (reverse("article_list"), a.get_absolute_url(), reverse("article_edit", args=[a.pk]),
                    reverse("article_history", args=[a.pk])):
            self.assertEqual(self.client.get(url).status_code, 200, url)


class TicketPageTests(Base):
    def test_suggests_same_model_first_then_same_type(self):
        t = make_ticket(3, eq_model="LaserJet M404", category="printing")
        same_type = Article.objects.create(title="Paper jams", body=".", category="printing")
        same_model = Article.objects.create(title="M404 driver", body=".", applies_to="Laserjet M404", category="software")
        Article.objects.create(title="Unrelated", body=".", category="network")
        Article.objects.create(title="Other model", body=".", applies_to="LaserJet M4040")
        self.assertEqual(Article.suggested_for(t), [same_model, same_type])
        same_type.tickets.add(t)
        self.assertEqual(Article.suggested_for(t), [same_model])

    def test_link_and_unlink(self):
        t = make_ticket(3)
        a = Article.objects.create(title="Paper jams", body=".")
        self.client.post(reverse("ticket_link_article", args=[3]), {"article": f"{a.pk} · Paper jams"})
        self.assertEqual(list(t.articles.all()), [a])
        self.client.post(reverse("ticket_unlink_article", args=[3, a.pk]))
        self.assertFalse(t.articles.exists())
        self.client.post(reverse("ticket_link_article", args=[3]), {"article": "paper JAMS"})
        self.assertEqual(list(t.articles.all()), [a])
        r = self.client.post(reverse("ticket_link_article", args=[3]), {"article": "Nope"}, follow=True)
        self.assertContains(r, "Nope")
