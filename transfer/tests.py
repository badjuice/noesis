import io
import json
import shutil
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from accounts.models import User
from common.models import Attachment, FileGroup, FileTag
from contacts.models import Collaborator, Email, Phone
from inventory.models import Equipment, EquipmentLink, normalize_code
from knowledge.models import Article, Tag
from reminders.models import Reminder
from tickets.models import Ticket, TicketLink, WorkLogEntry

from .backup import BackupError, export_backup, import_backup
from .sheets import export_workbook, read_spreadsheet

MEDIA = tempfile.mkdtemp()
IMPORTS = tempfile.mkdtemp()


def everything():
    return [Collaborator, Equipment, Ticket, Article, Tag, Reminder, Attachment, FileGroup, FileTag]


@override_settings(MEDIA_ROOT=MEDIA, IMPORT_DIR=IMPORTS)
class Base(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)
        shutil.rmtree(IMPORTS, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user("ana", password="x-pass-12345", display_name="Ana")
        self.client.force_login(self.user)

    def seed(self):
        old = timezone.now() - timedelta(days=400)
        marta = Collaborator.objects.create(name="Marta Silva", department="Finanças", notes="Prefere e-mail.")
        Phone.objects.create(collaborator=marta, number="4012", kind="extension", primary=True)
        Email.objects.create(collaborator=marta, address="marta@example.cv", primary=True)
        pc = Equipment.objects.create(kind="desktop", brand="HP", model="ProDesk 400 G7", asset_code="CMS-0087",
                                      serial="CZC123", assigned_to=marta)
        EquipmentLink.objects.create(equipment=pc, label="Manual", url="https://support.hp.com/")
        loose = Equipment.objects.create(kind="monitor", brand="Samsung", model="S24")  # no codes at all
        self.att = Attachment.objects.create(original_name="erro.txt", content_type="text/plain", size=5,
                                             sha256="x", uploaded_by=self.user)
        self.att.file.save("erro.txt", io.BytesIO(b"falha"), save=True)
        t1 = Ticket.objects.create(number=1, title="PC lento", req_name="Marta Silva", requester=marta, equipment=pc,
                                   category="fault", opened_at=old, assignee=self.user,
                                   description=f"Ver [o erro]({self.att.url}).\n\n- [ ] disco")
        self.att.ticket = t1
        self.att.save()
        t2 = Ticket.objects.create(number=2, title="Ecrã", req_name="Marta Silva", category="fault", equipment=loose)
        TicketLink.objects.create(from_ticket=t2, to_ticket=t1, kind="follow_up")
        WorkLogEntry.objects.create(ticket=t1, author=self.user, text="Troquei o disco.", minutes=30)
        t1.starred_by.add(self.user)
        a = Article.objects.create(title="Disco a falhar", body="## Solução\n\nTrocar.", created_by=self.user,
                                   updated_by=self.user, created_at=old, updated_at=old)
        a.tags.set([Tag.get("disco")])
        a.tickets.add(t1)
        a.snapshot(self.user)
        Reminder.objects.create(owner=self.user, text="Ligar à Marta", due_at=timezone.now() + timedelta(days=1), ticket=t1)
        other = User.objects.create_user("rui", password="x-pass-12345")
        Reminder.objects.create(owner=other, text="Privado do Rui", due_at=timezone.now())
        return old

    def wipe(self):
        for model in everything():
            model.objects.all().delete()


class RoundTripTests(Base):
    def test_everything_comes_back(self):
        old = self.seed()
        backup = export_backup(["contacts", "inventory", "tickets", "knowledge", "reminders"], self.user).read()
        self.wipe()
        report, manifest = import_backup(io.BytesIO(backup), self.user)

        self.assertEqual(manifest["sections"], ["contacts", "inventory", "tickets", "knowledge", "reminders"])
        added = {k: v["added"] for k, v in report.sections.items()}
        self.assertEqual(added, {"contacts": 1, "inventory": 2, "tickets": 2, "knowledge": 1, "reminders": 1})
        marta = Collaborator.objects.get()
        self.assertEqual((marta.phones.get().number, marta.emails.get().address), ("4012", "marta@example.cv"))
        pc = Equipment.objects.get(asset_code="CMS-0087")
        self.assertEqual((pc.assigned_to, pc.links.get().label), (marta, "Manual"))
        t1, t2 = Ticket.objects.get(number=1), Ticket.objects.get(number=2)
        self.assertEqual((t1.requester, t1.equipment, t1.assignee), (marta, pc, self.user))
        self.assertEqual(t2.equipment.model, "S24")
        self.assertEqual(abs((t1.opened_at - old).total_seconds()) < 1, True)
        self.assertEqual(t1.log.get().text, "Troquei o disco.")
        self.assertTrue(t1.starred_by.filter(pk=self.user.pk).exists())
        self.assertTrue(TicketLink.objects.filter(from_ticket=t2, to_ticket=t1, kind="follow_up").exists())
        article = Article.objects.get()
        self.assertEqual(([t.name for t in article.tags.all()], list(article.tickets.all())), (["disco"], [t1]))
        self.assertEqual(article.revisions.count(), 1)
        self.assertEqual(article.updated_at.date(), old.date())
        self.assertEqual(Reminder.objects.get().ticket, t1)  # only Ana's own reminder was exported

        # The attached file came back, linked to its ticket, and the text points at the new copy.
        att = Attachment.objects.get()
        self.assertEqual((att.ticket, att.original_name), (t1, "erro.txt"))
        self.assertIn(f"/files/a/{att.pk}/erro.txt", t1.description)
        with att.file.open("rb") as fh:
            self.assertEqual(fh.read(), b"falha")
        self.assertEqual(report.files, 1)

    def test_importing_again_adds_nothing(self):
        self.seed()
        backup = export_backup(["contacts", "inventory", "tickets", "knowledge", "reminders"], self.user).read()
        counts = [m.objects.count() for m in everything()]
        report, _m = import_backup(io.BytesIO(backup), self.user)
        self.assertEqual(report.total_added, 0)
        self.assertEqual([m.objects.count() for m in everything()], counts)
        self.assertEqual(report.sections["tickets"]["skipped"], ["T-0001 · PC lento", "T-0002 · Ecrã"])
        self.assertEqual(report.sections["inventory"]["skipped"], ["HP ProDesk 400 G7 (CMS-0087)", "Samsung S24"])

    def test_duplicates_ignore_case_and_accents(self):
        self.seed()
        backup = export_backup(["contacts", "knowledge"], self.user).read()
        self.wipe()
        Collaborator.objects.create(name="MARTA  SILVA")
        Article.objects.create(title="disco A FALHAR", body="x")
        report, _m = import_backup(io.BytesIO(backup), self.user)
        self.assertEqual(report.total_added, 0)

    def test_dry_run_saves_nothing(self):
        self.seed()
        backup = export_backup(["contacts", "inventory", "tickets", "knowledge", "reminders"], self.user).read()
        self.wipe()
        report, _m = import_backup(io.BytesIO(backup), self.user, dry_run=True)
        self.assertEqual(report.total_added, 7)
        self.assertEqual(report.files, 1)
        self.assertEqual(sum(m.objects.count() for m in everything()), 0)

    def test_one_section_links_to_what_is_already_there(self):
        self.seed()
        backup = export_backup(["tickets"], self.user).read()
        with zipfile.ZipFile(io.BytesIO(backup)) as zf:
            self.assertNotIn("contacts.json", zf.namelist())
            self.assertIn("tickets.json", zf.namelist())
        Ticket.objects.all().delete()
        report, _m = import_backup(io.BytesIO(backup), self.user)
        self.assertEqual(report.sections["tickets"]["added"], 2)
        t1 = Ticket.objects.get(number=1)
        self.assertEqual((t1.requester.name, t1.equipment.asset_code), ("Marta Silva", "CMS-0087"))

    def test_only_some_sections_of_a_full_backup(self):
        self.seed()
        backup = export_backup(["contacts", "inventory", "tickets", "knowledge", "reminders"], self.user).read()
        self.wipe()
        report, _m = import_backup(io.BytesIO(backup), self.user, sections=["knowledge"])
        self.assertEqual(list(report.sections), ["knowledge"])
        self.assertEqual((Article.objects.count(), Ticket.objects.count()), (1, 0))

    def test_unknown_people_are_left_blank(self):
        self.seed()
        backup = export_backup(["tickets"], self.user).read()
        Ticket.objects.all().delete()
        other = User.objects.create_user("bia", password="x-pass-12345")
        report, _m = import_backup(io.BytesIO(backup), other)
        self.assertEqual(report.unknown_people, set())  # "ana" exists here too
        self.user.username = "ana.old"
        self.user.save()
        Ticket.objects.all().delete()
        report, _m = import_backup(io.BytesIO(backup), other)
        self.assertEqual(report.unknown_people, {"ana"})
        self.assertIsNone(Ticket.objects.get(number=1).assignee)


class BadFileTests(Base):
    def zip_with(self, files):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            for name, data in files.items():
                zf.writestr(name, data)
        buf.seek(0)
        return buf

    def test_refused(self):
        cases = [
            io.BytesIO(b"not a zip"),
            self.zip_with({"other.txt": "x"}),
            self.zip_with({"manifest.json": json.dumps({"app": "other", "format": 1})}),
            self.zip_with({"manifest.json": json.dumps({"app": "noesis", "format": 99})}),
            self.zip_with({"manifest.json": json.dumps({"app": "noesis", "format": 1, "sections": ["tickets"]}),
                           "tickets.json": "{broken"}),
        ]
        for f in cases:
            with self.assertRaises(BackupError):
                import_backup(f, self.user)

    def test_strange_values_are_tidied(self):
        rows = [{"number": 7, "title": "x" * 500, "priority": "urgent!", "category": "??", "status": "nope",
                 "log": [{"text": "ok", "minutes": -5}, "junk"], "links": [{"to": 999}]},
                {"number": "abc"}, {"number": -1}]
        f = self.zip_with({"manifest.json": json.dumps({"app": "noesis", "format": 1, "sections": ["tickets"]}),
                           "tickets.json": json.dumps(rows)})
        report, _m = import_backup(f, self.user)
        t = Ticket.objects.get()
        self.assertEqual((t.number, len(t.title), t.priority, t.category, t.status), (7, 200, "normal", "other", ""))
        self.assertIsNone(t.log.get().minutes)
        self.assertEqual(report.total_added, 1)


class SpreadsheetTests(Base):
    def test_workbook_has_every_sheet_and_no_formulas(self):
        self.seed()
        Collaborator.objects.create(name="=1+1 tricky")
        wb = load_workbook(export_workbook(["contacts", "inventory", "tickets", "knowledge", "reminders"], self.user))
        self.assertEqual(len(wb.sheetnames), 6)  # tickets has a work log sheet too
        contacts = wb.worksheets[0]
        values = [row[0] for row in contacts.iter_rows(min_row=2, values_only=True)]
        self.assertIn("=1+1 tricky", values)
        self.assertEqual(contacts.cell(row=values.index("=1+1 tricky") + 2, column=1).data_type, "s")
        reminders = wb.worksheets[-1]
        self.assertEqual([r[0] for r in reminders.iter_rows(min_row=2, values_only=True)], ["Ligar à Marta"])

    def test_contacts_from_csv_with_portuguese_headings(self):
        Collaborator.objects.create(name="João Tavares")
        csv_text = ("Nome;Departamento / serviço;Telefones;E-mails\n"
                    "Carla Fortes;Gabinete;\"4031 (Extensão); 912 345 678 (Telemóvel)\";carla@example.cv\n"
                    "joao tavares;Urbanismo;;\n;;;\n")
        data = read_spreadsheet(io.BytesIO(csv_text.encode("utf-8-sig")), "contactos.csv")
        self.assertEqual([r["name"] for r in data["contacts"]], ["Carla Fortes", "joao tavares"])
        carla = data["contacts"][0]
        self.assertEqual(carla["department"], "Gabinete")
        self.assertEqual([(p["number"], p["kind"]) for p in carla["phones"]], [("4031", "extension"), ("912 345 678", "mobile")])
        from .backup import import_records

        report = import_records(data, self.user)
        self.assertEqual((report.total_added, report.sections["contacts"]["skipped"]), (1, ["joao tavares"]))

    def test_inventory_and_contacts_from_one_workbook(self):
        wb = Workbook()
        ws = wb.active
        ws.title = "Contacts"
        ws.append(["Name", "Phones", "E-mails"])
        ws.append(["Lina Santos", "4001 (Extension); 238 000 000 (Institutional)", "lina@example.cv (Personal)"])
        inv = wb.create_sheet("Inventário")
        inv.append(["N.º Património / Inventário", "Tipo", "Marca", "Modelo", "Utilizado por", "Estado"])
        inv.append(["cms 0300", "Impressora", "Kyocera", "TASKalfa", "Lina Santos", "Em reparação"])
        inv.append(["", "Scanner de mão", "Zebra", "DS2208", "", ""])
        buf = io.BytesIO()
        wb.save(buf)
        self.client.post(reverse("data_import"), {"file": SimpleUploadedFile("lista.xlsx", buf.getvalue())})
        token = next(p.name for p in Path(IMPORTS).iterdir() if p.suffix == ".xlsx")
        self.client.post(reverse("data_import_confirm"), {"token": token, "section": ["contacts", "inventory"]})
        lina = Collaborator.objects.get(name="Lina Santos")
        self.assertEqual([(p.number, p.kind, p.primary) for p in lina.phones.order_by("pk")],
                         [("4001", "extension", True), ("238 000 000", "institutional", False)])
        self.assertEqual(lina.emails.get().kind, "personal")
        printer = Equipment.objects.get(brand="Kyocera")
        self.assertEqual((printer.kind, printer.status, printer.assigned_to, printer.asset_code),
                         ("printer", "in_repair", lina, normalize_code("cms 0300")))
        scanner = Equipment.objects.get(brand="Zebra")
        self.assertEqual((scanner.kind, scanner.kind_other), ("other", "Scanner de mão"))

    def test_a_spreadsheet_without_known_columns(self):
        with self.assertRaises(BackupError):
            read_spreadsheet(io.BytesIO(b"foo;bar\n1;2\n"), "x.csv")


class PageTests(Base):
    def test_page_and_menu(self):
        page = self.client.get(reverse("data"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'value="reminders"')
        self.assertContains(self.client.get("/"), reverse("data"))

    def test_download_backup_and_spreadsheet(self):
        self.seed()
        r = self.client.get(reverse("data_export"), {"section": ["tickets", "knowledge"], "format": "zip"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("tickets-knowledge.zip", r["Content-Disposition"])
        with zipfile.ZipFile(io.BytesIO(b"".join(r.streaming_content))) as zf:
            self.assertEqual(json.loads(zf.read("manifest.json"))["counts"], {"tickets": 2, "knowledge": 1})
        r = self.client.get(reverse("data_export"), {"section": ["contacts"], "format": "xlsx"})
        self.assertIn(".xlsx", r["Content-Disposition"])
        self.assertRedirects(self.client.get(reverse("data_export"), {"format": "zip"}), reverse("data"))

    def test_preview_then_confirm(self):
        self.seed()
        backup = export_backup(["contacts", "inventory", "tickets", "knowledge", "reminders"], self.user).read()
        self.wipe()
        page = self.client.post(reverse("data_import"), {"file": SimpleUploadedFile("noesis.zip", backup)})
        self.assertEqual(page.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 0)  # only a preview
        token = page.context["token"]
        self.assertTrue((Path(IMPORTS) / token).exists())
        done = self.client.post(reverse("data_import_confirm"), {"token": token, "section": ["tickets", "contacts"]})
        self.assertTrue(done.context["done"])
        self.assertEqual((Ticket.objects.count(), Collaborator.objects.count(), Article.objects.count()), (2, 1, 0))
        self.assertFalse((Path(IMPORTS) / token).exists())
        # The same token can't be used twice, and a made-up one is refused.
        for token in (token, "../../secret_key"):
            r = self.client.post(reverse("data_import_confirm"), {"token": token, "section": ["tickets"]})
            self.assertRedirects(r, reverse("data"))

    def test_wrong_file_type(self):
        r = self.client.post(reverse("data_import"), {"file": SimpleUploadedFile("x.pdf", b"%PDF")})
        self.assertRedirects(r, reverse("data"))
        r = self.client.post(reverse("data_import"), {"file": SimpleUploadedFile("x.zip", b"nope")})
        self.assertRedirects(r, reverse("data"))


class ClearTests(Base):
    """Delete all data: only with the typed word and the password; accounts and preferences stay."""

    def test_needs_the_word_and_the_password(self):
        self.seed()
        for data in ({"confirm": "APAGAR", "password": "wrong"}, {"confirm": "apaga", "password": "x-pass-12345"}, {}):
            r = self.client.post(reverse("data_clear"), data, follow=True)
            self.assertContains(r, "Nada foi apagado")
        self.assertEqual(Ticket.objects.count(), 2)
        self.assertEqual(self.client.get(reverse("data_clear")).status_code, 405)

    def test_deletes_everything_but_accounts(self):
        self.seed()
        path = Path(self.att.file.path)
        self.assertTrue(path.exists())
        self.user.theme = "logo"
        self.user.save()
        r = self.client.post(reverse("data_clear"), {"confirm": " apagar ", "password": "x-pass-12345"}, follow=True)
        self.assertContains(r, "Todos os dados foram apagados")
        for model in (Collaborator, Phone, Email, Equipment, EquipmentLink, Ticket, WorkLogEntry, TicketLink,
                      Article, Tag, Attachment):
            self.assertFalse(model.objects.exists(), model.__name__)
        self.assertFalse(path.exists())  # the attached file is gone from the disk too
        self.assertEqual(list(Reminder.objects.values_list("text", flat=True)), ["Privado do Rui"])  # only yours
        self.assertEqual(User.objects.count(), 2)
        self.user.refresh_from_db()
        self.assertEqual(self.user.theme, "logo")


class FileGroupsAndTagsBackupTests(Base):
    def test_groups_and_tags_come_back(self):
        t = Ticket.objects.create(number=7, title="Fotos", req_name="Rui")
        invoice, before = FileTag.objects.create(name="Fatura", hue=40), FileTag.objects.create(name="Antes", hue=220)
        group = FileGroup.objects.create(ticket=t, tag=before)
        for n, name in enumerate(["b.txt", "a.txt"], 1):
            a = Attachment.from_upload(SimpleUploadedFile(name, name.encode(), "text/plain"), self.user, ticket=t)
            a.group, a.position = group, n
            a.save()
        alone = Attachment.from_upload(SimpleUploadedFile("fatura.txt", b"f", "text/plain"), self.user, ticket=t)
        alone.tag = invoice
        alone.save()
        backup = export_backup(["tickets"], self.user).read()
        self.wipe()
        import_backup(io.BytesIO(backup), self.user)

        t = Ticket.objects.get(number=7)
        group = FileGroup.objects.get(ticket=t)
        self.assertEqual(group.tag.name, "Antes")
        self.assertEqual([a.original_name for a in group.files.order_by("position")], ["b.txt", "a.txt"])
        self.assertEqual((Attachment.objects.get(original_name="fatura.txt").tag.name, FileTag.objects.get(name="Fatura").hue), ("Fatura", 40))


class SnapshotTests(TestCase):
    """The complete copy: the database and files, accounts too; restoring replaces everything (transfer/snapshot.py)."""

    def setUp(self):
        import tempfile
        from pathlib import Path

        from django.test import override_settings
        self.tmp = Path(tempfile.mkdtemp())
        self.media = self.tmp / "files"
        self.media.mkdir()
        self.settings_cm = override_settings(DATA_DIR=self.tmp, MEDIA_ROOT=self.media, IMPORT_DIR=self.tmp / "imports")
        self.settings_cm.enable()
        from accounts.models import User
        self.user = User.objects.create_user("tec", password="pw-12345678", display_name="Rita Gomes")
        self.client.force_login(self.user)

    def tearDown(self):
        import shutil
        self.settings_cm.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_needs_the_password(self):
        r = self.client.post("/data/snapshot/", {"password": "wrong"})
        self.assertEqual(r.status_code, 302)

    def test_make_and_inspect(self):
        import zipfile
        from unittest import mock

        from transfer import snapshot
        (self.media / "avatars").mkdir()
        (self.media / "avatars" / "a.webp").write_bytes(b"pic")
        (self.media / "previews").mkdir()
        (self.media / "previews" / "x.pdf").write_bytes(b"made again")
        # The test database lives in memory: the copy is made from a small SQLite file standing in for it.
        db = self.tmp / "live.sqlite3"
        import sqlite3
        con = sqlite3.connect(db)
        con.executescript("CREATE TABLE accounts_user (id INTEGER PRIMARY KEY, username TEXT); INSERT INTO accounts_user (username) VALUES ('tec');"
                          "CREATE TABLE tickets_ticket (id INTEGER PRIMARY KEY);")
        con.close()
        with mock.patch.object(snapshot, "_db_path", return_value=db), mock.patch.object(snapshot, "available", return_value=True):
            path = snapshot.make()
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
            self.assertIn("noesis-snapshot.json", names)
            self.assertIn("noesis.sqlite3", names)
            self.assertIn("files/avatars/a.webp", names)
            self.assertNotIn("files/previews/x.pdf", names)  # made again when needed
            info = snapshot.inspect(path)
            self.assertEqual(info["counts"]["users"], 1)
            self.assertEqual(info["counts"]["usernames"], ["tec"])

    def test_refuses_other_zips_and_newer_copies(self):
        import io
        import json
        import zipfile

        from transfer import snapshot
        plain = self.tmp / "plain.zip"
        with zipfile.ZipFile(plain, "w") as zf:
            zf.writestr("contacts.json", "[]")
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.inspect(plain)
        newer = self.tmp / "newer.zip"
        with zipfile.ZipFile(newer, "w") as zf:
            zf.writestr("noesis-snapshot.json", json.dumps({"kind": "noesis-snapshot", "version": "9.0", "migrations": ["tickets.9999_future"]}))
            zf.writestr("noesis.sqlite3", b"")
        with self.assertRaisesRegex(snapshot.SnapshotError, "9.0"):
            snapshot.inspect(newer)

    def test_restore_asks_for_the_word_and_password(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        r = self.client.post("/data/snapshot/restore/", {"confirm": "nope", "password": "pw-12345678",
                                                         "file": SimpleUploadedFile("c.zip", b"x")})
        self.assertRedirects(r, "/data/#snapshot", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/").status_code, 200)  # still logged in: nothing happened
