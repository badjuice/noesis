import json
from datetime import timedelta

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext

from accounts.models import User
from common.models import Attachment
from contacts.models import Collaborator
from inventory.models import Equipment

from .models import Ticket, TicketLink, WorkLogEntry, refresh_open_tickets


def make_ticket(number, **kw):
    kw.setdefault("title", f"Ticket {number}")
    kw.setdefault("req_name", "Someone")
    kw.setdefault("category", "fault")
    kw.setdefault("opened_at", timezone.now())
    return Ticket.objects.create(number=number, **kw)


def form_data(**kw):
    """A valid POST for the ticket form, with the checkboxes ticked like the browser sends them."""
    data = {"number": "", "title": "Printer jams", "opened_date": "2026-12-17", "opened_time": "09:00", "priority": "normal",
            "req_name": "Marta Silva", "category": "fault", "save_contact": "on", "track_inventory": "on"}
    data.update(kw)
    return {k: v for k, v in data.items() if v is not None}


class Base(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("tech", password="x-pass-12345", display_name="Tech")
        self.client.force_login(self.user)


class StatusTests(Base):
    def test_open_results_keep_ticket_open(self):
        t = make_ticket(1)
        for status in ("pending", "sent_repair", "awaiting_part", "partial"):
            self.client.post(reverse("ticket_status", args=[1]), {"status": status})
            t.refresh_from_db()
            self.assertEqual(t.status, status)
            self.assertFalse(t.is_closed)
            self.assertIsNone(t.closed_at)

    def test_final_results_close_ticket(self):
        for n, status in enumerate(("solved", "unsolved", "replacement"), start=1):
            make_ticket(n)
            self.client.post(reverse("ticket_status", args=[n]), {"status": status})
            t = Ticket.objects.get(number=n)
            self.assertTrue(t.is_closed, status)
            self.assertIsNotNone(t.closed_at)
            self.assertEqual(t.closed_by, self.user)
            self.assertTrue(t.log.filter(is_event=True).exists())

    def test_closed_ticket_never_reopens(self):
        make_ticket(1)
        self.client.post(reverse("ticket_status", args=[1]), {"status": "solved"})
        r = self.client.post(reverse("ticket_status", args=[1]), {"status": "pending"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Ticket.objects.get(number=1).status, "solved")

    def test_unknown_status_rejected(self):
        make_ticket(1)
        r = self.client.post(reverse("ticket_status", args=[1]), {"status": "nonsense"})
        self.assertEqual(r.status_code, 400)


class ReadOnlyTests(Base):
    def setUp(self):
        super().setUp()
        self.t = make_ticket(1, status="solved", closed_at=timezone.now())

    def test_edit_redirects(self):
        r = self.client.get(reverse("ticket_edit", args=[1]))
        self.assertRedirects(r, self.t.get_absolute_url())
        r = self.client.post(reverse("ticket_edit", args=[1]), form_data(number="1", title="Changed"))
        self.assertEqual(Ticket.objects.get(number=1).title, "Ticket 1")

    def test_no_log_entries(self):
        r = self.client.post(reverse("ticket_add_log", args=[1]), {"text": "late note"})
        self.assertEqual(r.status_code, 400)
        self.assertFalse(WorkLogEntry.objects.exists())

    def test_only_signed_form_can_be_attached(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.post(reverse("ticket_upload", args=[1]), {"file": SimpleUploadedFile("a.txt", b"x")})
        self.assertFalse(self.t.attachments.exists())
        with self.settings(MEDIA_ROOT=self._tmp()):
            self.client.post(reverse("ticket_upload", args=[1]),
                             {"file": SimpleUploadedFile("scan.pdf", b"%PDF-1.4 signed"), "kind": "signed_form"})
        self.assertTrue(self.t.has_signed_form)

    def _tmp(self):
        import tempfile
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return d.name


class DateTimeFieldTests(Base):
    """Opening and conclusion are each typed as a date and a time side by side."""

    def test_opening_is_saved_from_date_and_time(self):
        self.client.post(reverse("ticket_new"), form_data(number="1", end_date="2026-12-18", end_time="10:15"))
        t = Ticket.objects.get(number=1)
        opened = timezone.localtime(t.opened_at)
        self.assertEqual((opened.date().isoformat(), opened.strftime("%H:%M")), ("2026-12-17", "09:00"))
        self.assertEqual((t.end_date.isoformat(), t.end_time.strftime("%H:%M")), ("2026-12-18", "10:15"))

    def test_conclusion_before_opening_is_refused(self):
        r = self.client.post(reverse("ticket_new"), form_data(number="1", end_date="2026-12-16"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Ticket.objects.exists())

    def test_conclusion_time_needs_a_date(self):
        self.client.post(reverse("ticket_new"), form_data(number="1", end_time="10:00"))
        self.assertFalse(Ticket.objects.exists())

    def test_edit_shows_the_saved_opening(self):
        from datetime import datetime
        t = make_ticket(5, opened_at=timezone.make_aware(datetime(2026, 3, 2, 23, 30)))
        r = self.client.get(reverse("ticket_edit", args=[t.number]))
        self.assertContains(r, 'value="2026-03-02"')
        self.assertContains(r, 'value="23:30"')


class FormTests(Base):
    def test_numbers_follow_on(self):
        make_ticket(41)
        self.client.post(reverse("ticket_new"), form_data())
        self.assertTrue(Ticket.objects.filter(number=42).exists())
        self.assertEqual(Ticket.objects.get(number=42).code, "T-0042")

    def test_os_only_for_computers(self):
        self.client.post(reverse("ticket_new"), form_data(number="1", eq_kind="printer", eq_brand="HP", eq_os="Windows 11"))
        t = Ticket.objects.get(number=1)
        self.assertEqual(t.eq_os, "")
        self.assertEqual(t.equipment.operating_system, "")
        self.client.post(reverse("ticket_new"), form_data(number="2", eq_kind="laptop", eq_brand="Dell", eq_os="Windows 11"))
        self.assertEqual(Ticket.objects.get(number=2).eq_os, "Windows 11")

    def test_typed_records_are_saved_by_default(self):
        self.client.post(reverse("ticket_new"), form_data(
            number="1", req_phone="4012", req_email="m@example.cv", eq_kind="desktop", eq_brand="HP", eq_asset_code="cms-1"))
        t = Ticket.objects.get(number=1)
        self.assertEqual(t.requester.name, "Marta Silva")
        self.assertEqual(t.requester.primary_phone.number, "4012")
        self.assertEqual(t.equipment.asset_code, "CMS-1")
        self.assertEqual(t.equipment.assigned_to, t.requester)

    def test_unticked_boxes_keep_records_out(self):
        self.client.post(reverse("ticket_new"), form_data(
            number="1", save_contact=None, track_inventory=None, eq_kind="phone", eq_brand="Samsung"))
        t = Ticket.objects.get(number=1)
        self.assertIsNone(t.requester)
        self.assertIsNone(t.equipment)
        self.assertEqual(t.eq_brand, "Samsung")
        self.assertFalse(Collaborator.objects.exists())
        self.assertFalse(Equipment.objects.exists())

    def test_duplicate_asset_code_or_serial_is_refused(self):
        Equipment.objects.create(kind="desktop", brand="HP", asset_code="CMS-0087", serial="CZC1")
        for extra in ({"eq_asset_code": " cms-0087"}, {"eq_serial": "czc1"}):
            r = self.client.post(reverse("ticket_new"), form_data(number="1", eq_kind="desktop", eq_brand="X", **extra))
            self.assertEqual(r.status_code, 200)
            self.assertIsNotNone(r.context["form"].duplicate)
        self.assertFalse(Ticket.objects.exists())
        self.assertEqual(Equipment.objects.count(), 1)

    def test_linked_record_is_copied(self):
        c = Collaborator.objects.create(name="João Tavares", department="Urbanismo")
        e = Equipment.objects.create(kind="desktop", brand="Dell", model="3080", asset_code="CMS-0110", assigned_to=c)
        self.client.post(reverse("ticket_new"), form_data(number="1", req_name="typed over", requester_id=c.pk, equipment_id=e.pk))
        t = Ticket.objects.get(number=1)
        self.assertEqual((t.req_name, t.req_department, t.eq_model), ("João Tavares", "Urbanismo", "3080"))
        self.assertEqual(Collaborator.objects.count(), 1)

    def test_related_ticket_gets_link(self):
        make_ticket(1, status="unsolved", closed_at=timezone.now())
        self.client.post(reverse("ticket_new") + "?from=1", form_data(number="2", link_from="1"))
        self.assertTrue(TicketLink.objects.filter(from_ticket__number=2, to_ticket__number=1, kind="follow_up").exists())


class NoRetypingTests(Base):
    """Details already saved or written before are offered again instead of typed twice."""

    def setUp(self):
        super().setUp()
        self.marta = Collaborator.objects.create(name="Marta Silva", role="Contabilista", department="Finanças")
        self.marta.phones.create(kind="extension", number="4012", primary=True)

    def save(self, **kw):
        return self.client.post(reverse("ticket_new"), form_data(number="1", **kw))

    def test_known_name_links_the_contact_and_fills_the_rest(self):
        self.save(req_name=" marta  SILVA ", req_department="finanças")
        t = Ticket.objects.get(number=1)
        self.assertEqual(t.requester, self.marta)
        self.assertEqual((t.req_name, t.req_role, t.req_phone), ("Marta Silva", "Contabilista", "4012"))
        self.assertEqual(Collaborator.objects.count(), 1)

    def test_known_name_with_other_details_asks_first(self):
        r = self.save(req_department="Urbanismo")
        self.assertEqual(r.context["form"].same_name, [self.marta])
        self.assertContains(r, 'data-group="requester"')
        self.assertFalse(Ticket.objects.exists())

    def test_two_people_with_the_same_name_asks_first(self):
        Collaborator.objects.create(name="Marta Silva", department="Urbanismo")
        self.assertEqual(len(self.save().context["form"].same_name), 2)
        self.assertFalse(Ticket.objects.exists())

    def test_unticked_box_keeps_the_typed_details(self):
        self.save(req_department="Urbanismo", save_contact=None)
        t = Ticket.objects.get(number=1)
        self.assertIsNone(t.requester)
        self.assertEqual(t.req_department, "Urbanismo")

    def test_contact_and_equipment_problems_show_together(self):
        Equipment.objects.create(kind="desktop", brand="HP", asset_code="CMS-1")
        form = self.save(req_department="Urbanismo", eq_kind="desktop", eq_asset_code="cms-1").context["form"]
        self.assertTrue(form.same_name and form.duplicate)

    def test_form_suggests_values_typed_before(self):
        Equipment.objects.create(kind="laptop", brand="Dell", model="Latitude 5440", location="Sala 2")
        r = self.client.get(reverse("ticket_new"))
        for value in ("Finanças", "Contabilista", "Dell", "Sala 2"):
            self.assertContains(r, f'<option value="{value}">')
        self.assertContains(r, 'value="Latitude 5440" data-brand="Dell" data-kind="laptop"')

    def test_device_brings_the_person_who_uses_it(self):
        Equipment.objects.create(kind="laptop", brand="Dell", assigned_to=self.marta)
        (_e, data), = self.client.get(reverse("equipment_picker"), {"q": "dell"}).context["items"]
        self.assertEqual(json.loads(data)["user"]["name"], "Marta Silva")


class ReuseTests(Base):
    def texts(self, **params):
        return [i["text"] for i in self.client.get(reverse("ticket_reuse"), params).context["items"]]

    def log(self, ticket, text, **kw):
        return WorkLogEntry.objects.create(ticket=ticket, author=self.user, text=text, **kw)

    def test_work_log_same_type_first_without_repeats_or_events(self):
        fault, email = make_ticket(1), make_ticket(2, category="email")
        self.log(fault, "Limpo o rolo.")
        self.log(fault, "limpo  o rolo.")
        self.log(email, "Conta criada.")
        self.log(email, "Result", is_event=True)
        now = make_ticket(3, category="email")
        self.assertEqual(self.texts(kind="log", ticket=now.number), ["Conta criada.", "limpo  o rolo."])
        self.assertEqual(self.texts(kind="log", category="fault")[0], "limpo  o rolo.")
        self.assertEqual(self.texts(kind="log", q="conta"), ["Conta criada."])

    def test_observations_start_with_own_work_log(self):
        make_ticket(1, observations="Trocar o toner em breve.")
        now = make_ticket(2, observations="o meu texto")
        self.log(now, "Substituído o rolo.")
        self.assertEqual(self.texts(kind="observations", ticket=2), ["Substituído o rolo.", "Trocar o toner em breve."])

    def test_pasted_files_are_left_out(self):
        self.log(make_ticket(1), "Feito. ![ecrã](/files/a/7/ecra.webp)")
        self.log(make_ticket(2), "![ecrã](/files/a/8/ecra.webp)")
        self.assertEqual(self.texts(kind="log"), ["Feito."])


class ResultTextTests(Base):
    def post(self, **data):
        return self.client.post(reverse("ticket_status", args=[1]), data)

    def test_observations_saved_with_the_result(self):
        make_ticket(1)
        self.post(status="solved", observations="Tudo a funcionar.")
        t = Ticket.objects.get(number=1)
        self.assertTrue(t.is_closed)
        self.assertEqual(t.observations, "Tudo a funcionar.")

    def test_observations_alone_keep_the_ticket_open(self):
        make_ticket(1)
        self.post(observations="A aguardar resposta.")
        t = Ticket.objects.get(number=1)
        self.assertEqual((t.status, t.observations), ("", "A aguardar resposta."))

    def test_result_alone_keeps_the_observations(self):
        make_ticket(1, observations="Já escrito.")
        self.post(status="pending")
        self.assertEqual(Ticket.objects.get(number=1).observations, "Já escrito.")

    def test_closed_ticket_text_cannot_change(self):
        make_ticket(1, status="solved", closed_at=timezone.now(), observations="Final.")
        self.assertEqual(self.post(observations="Outro").status_code, 400)
        self.assertEqual(Ticket.objects.get(number=1).observations, "Final.")


class PrintTests(Base):
    def page(self):
        return self.client.get(reverse("ticket_print", args=[1]))

    def test_uses_the_wording_of_the_paper_form(self):
        make_ticket(1, status="awaiting_part")
        r = self.page()
        for label in ("Parcialmente resolvido", "Encaminhado para reparação", "Substituição necessária", "Acesso<"):
            self.assertContains(r, f"☐ {label}")
        self.assertContains(r, "☒ A aguardar peça / material")

    def test_empty_dates_leave_lines_to_fill_in_by_hand(self):
        make_ticket(1)
        self.assertContains(self.page(), "Data da Intervenção: ____ / ____ / ______")

    def test_work_log_is_printed_without_events(self):
        t = make_ticket(1)
        self.assertNotContains(self.page(), "Trabalho realizado")
        WorkLogEntry.objects.create(ticket=t, author=self.user, text="Limpo o rolo.", minutes=10)
        WorkLogEntry.objects.create(ticket=t, author=self.user, text="Evento interno", is_event=True)
        r = self.page()
        self.assertContains(r, "Trabalho realizado", count=1)
        self.assertContains(r, "Limpo o rolo.")
        self.assertNotContains(r, "Evento interno")


class DashboardTests(Base):
    def test_most_urgent_first(self):
        for n, p in enumerate(("low", "critical", "normal", "high"), start=1):
            make_ticket(n, assignee=self.user, priority=p)
        r = self.client.get(reverse("dashboard"))
        self.assertEqual([t.priority for t in r.context["my_open"]], ["critical", "high", "normal", "low"])


class SnapshotTests(TestCase):
    def test_edits_reach_open_tickets_only(self):
        c = Collaborator.objects.create(name="Old Name")
        e = Equipment.objects.create(kind="desktop", brand="HP", location="Room 1")
        open_t = make_ticket(1, requester=c, equipment=e)
        closed_t = make_ticket(2, requester=c, equipment=e, status="solved", closed_at=timezone.now())
        for t in (open_t, closed_t):
            t.copy_requester(c)
            t.copy_equipment(e)
            t.save()
        c.name, e.location = "New Name", "Room 2"
        c.save()
        e.save()
        refresh_open_tickets(collaborator=c)
        refresh_open_tickets(equipment=e)
        open_t.refresh_from_db()
        closed_t.refresh_from_db()
        # The location says where the work was done: it stays when the device moves.
        self.assertEqual((open_t.req_name, open_t.eq_location), ("New Name", "Room 1"))
        self.assertEqual((closed_t.req_name, closed_t.eq_location), ("Old Name", "Room 1"))

    def test_corrections_can_reach_closed_tickets(self):
        c = Collaborator.objects.create(name="Ana")
        e = Equipment.objects.create(kind="other", kind_other="Projetor", brand="Epson")
        t = make_ticket(1, status="solved", closed_at=timezone.now())
        t.copy_requester(c)
        t.copy_equipment(e)
        t.save()
        c.name, e.model = "Ana Rita", "Modelo 2"
        c.save()
        e.save()
        refresh_open_tickets(collaborator=c, closed_too=True)
        refresh_open_tickets(equipment=e, closed_too=True)
        t.refresh_from_db()
        self.assertEqual((t.req_name, t.eq_model), ("Ana Rita", "Modelo 2"))

    def test_device_location_fills_an_empty_one(self):
        e = Equipment.objects.create(kind="desktop", brand="HP", location="Room 1")
        t = make_ticket(1)
        t.copy_equipment(e)
        self.assertEqual(t.eq_location, "Room 1")


class ListTests(Base):
    def setUp(self):
        super().setUp()
        other = User.objects.create_user("other")
        self.mine = make_ticket(1, assignee=self.user, status="pending")
        self.theirs = make_ticket(2, assignee=other)
        self.nobody = make_ticket(3, eq_asset_code="CMS-0203")
        self.closed = make_ticket(4, assignee=self.user, status="solved", closed_at=timezone.now())
        self.mine.starred_by.add(self.user)

    def numbers(self, **params):
        r = self.client.get(reverse("ticket_list"), params)
        return sorted(t.number for t in r.context["tickets"])

    def test_filters(self):
        self.assertEqual(self.numbers(), [1, 2, 3, 4])
        self.assertEqual(self.numbers(f="mine"), [1, 4])
        self.assertEqual(self.numbers(f="assigned"), [1, 2, 4])
        self.assertEqual(self.numbers(f="unassigned"), [3])
        self.assertEqual(self.numbers(f="starred"), [1])
        self.assertEqual(self.numbers(f="open"), [1, 2, 3])
        self.assertEqual(self.numbers(f="closed"), [4])
        self.assertEqual(self.numbers(f="unsigned"), [4])
        self.assertEqual(self.numbers(result="none"), [2, 3])
        self.assertEqual(self.numbers(result="pending"), [1])

    def test_search(self):
        self.assertEqual(self.numbers(q="T-0003"), [3])
        self.assertEqual(self.numbers(q="#2"), [2])
        self.assertEqual(self.numbers(q="cms-0203"), [3])

    def test_requester_equipment_technician_and_dates(self):
        from datetime import datetime, timedelta
        marta = Collaborator.objects.create(name="Marta Silva")
        pc = Equipment.objects.create(kind="desktop", model="OptiPlex 7010", asset_code="CMS-0087")
        make_ticket(5, req_name="Marta Silva", requester=marta, equipment=pc, eq_asset_code="CMS-0087",
                    opened_at=timezone.make_aware(datetime(2026, 3, 2, 23, 30)))
        make_ticket(6, req_name="Rui", eq_model="OptiPlex 7010", opened_at=timezone.now() - timedelta(days=400))
        self.assertEqual(self.numbers(requester="marta"), [5])
        self.assertEqual(self.numbers(requester="  Marta   Silva "), [5])
        self.assertEqual(self.numbers(equipment="cms-0087"), [5])
        self.assertEqual(self.numbers(equipment="CMS-0203"), [3])
        self.assertEqual(self.numbers(equipment="optiplex"), [5, 6])
        self.assertEqual(self.numbers(tech=self.user.pk), [1, 4])
        self.assertEqual(self.numbers(tech="none"), [3, 5, 6])
        # Both ends are included, and the day is the local one.
        self.assertEqual(self.numbers(**{"from": "2026-03-02", "to": "2026-03-02"}), [5])
        self.assertEqual(self.numbers(**{"from": "2026-03-03", "to": "2026-03-03"}), [])  # 00:30 UTC
        self.assertEqual(self.numbers(**{"from": "2026-03-02", "to": "2026-03-01"}), [5])  # swapped
        self.assertEqual(self.numbers(**{"from": "not a date"}), [1, 2, 3, 4, 5, 6])
        self.assertEqual(self.numbers(f="mine", equipment="optiplex"), [])

    def test_count_and_clear_link(self):
        page = self.client.get(reverse("ticket_list")).content.decode()
        self.assertIn("4 tickets", page)
        clear = 'class="btn btn-ghost btn-sm clear-filters" href="/tickets/"'
        self.assertNotIn(clear, page)
        part = self.client.get(reverse("ticket_list"), {"f": "open", "requester": "x"}, HTTP_HX_REQUEST="true")
        html = part.content.decode()
        self.assertIn("0 tickets", html)
        self.assertIn(clear, html)
        self.assertIn('id="more-count" hx-swap-oob="innerHTML">· 1', html)

    def test_technician_filter_only_for_teams(self):
        page = lambda: self.client.get(reverse("ticket_list")).content.decode()  # noqa: E731
        self.assertIn('name="tech"', page())
        User.objects.filter(username="other").update(is_active=False)
        self.assertNotIn('name="tech"', page())

    def test_sidebar_marks_only_current_section(self):
        r = self.client.get(reverse("ticket_list"))
        self.assertEqual(r.content.decode().count('aria-current="page"'), 1)

    def test_pages_render(self):
        for name, args in [("dashboard", []), ("ticket_new", []), ("ticket_detail", [1]), ("ticket_edit", [1]),
                           ("ticket_print", [4]), ("contact_list", []), ("equipment_list", [])]:
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200, name)


class LogTests(Base):
    def test_edit_keeps_history(self):
        t = make_ticket(1)
        self.client.post(reverse("ticket_add_log", args=[1]), {"text": "Installed Windows 10", "minutes": "30"})
        entry = t.log.get()
        self.client.post(reverse("ticket_edit_log", args=[1, entry.pk]), {"text": "Installed Windows 11", "minutes": "30"})
        entry.refresh_from_db()
        self.assertEqual(entry.text, "Installed Windows 11")
        self.assertEqual(entry.history[0]["text"], "Installed Windows 10")
        self.assertIsNotNone(entry.edited_at)


def said(message, **values):
    """A message as the app writes it: in the default language, the one pages use in tests."""
    with translation.override(settings.LANGUAGE_CODE):
        return gettext(message) % values


class AssignTests(Base):
    def setUp(self):
        super().setUp()
        self.t = make_ticket(1)
        self.url = reverse("ticket_assign", args=[1])

    def events(self):
        return [(e.event, e.event_data) for e in self.t.log.filter(is_event=True).order_by("pk")]

    def test_assign_to_me_and_unassign(self):
        page = self.client.get(self.t.get_absolute_url())
        self.assertContains(page, 'value="me"')
        self.assertNotContains(page, 'name="assignee"')  # only one technician: buttons, no list

        self.client.post(self.url, {"to": "me"})
        self.t.refresh_from_db()
        self.assertEqual(self.t.assignee, self.user)
        self.assertContains(self.client.get(self.t.get_absolute_url()), 'name="to" value=""')

        self.client.post(self.url, {"to": ""})
        self.t.refresh_from_db()
        self.assertIsNone(self.t.assignee)
        self.assertEqual(self.events(), [("assigned", {"name": "Tech"}), ("unassigned", {"name": "Tech"})])

    def test_pick_another_technician(self):
        ana = User.objects.create_user("ana", password="x-pass-12345", display_name="Ana")
        User.objects.create_user("gone", password="x-pass-12345", is_active=False)
        page = self.client.get(self.t.get_absolute_url())
        self.assertContains(page, f'<option value="{ana.pk}">Ana</option>', html=True)
        self.assertNotContains(page, "gone")

        self.client.post(self.url, {"assignee": ana.pk})
        self.t.refresh_from_db()
        self.assertEqual(self.t.assignee, ana)
        self.assertEqual(self.events(), [("assigned", {"name": "Ana"})])
        # Choosing the same one again changes nothing and logs nothing.
        self.client.post(self.url, {"assignee": ana.pk})
        self.assertEqual(len(self.events()), 1)

    def test_bad_values(self):
        gone = User.objects.create_user("gone", password="x-pass-12345", is_active=False)
        for value in ("abc", "9999", str(gone.pk)):
            self.assertEqual(self.client.post(self.url, {"assignee": value}).status_code, 400)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_closed_ticket_is_left_alone(self):
        self.t.status = "solved"
        self.t.closed_at = timezone.now()
        self.t.save()
        self.assertEqual(self.client.post(self.url, {"to": "me"}).status_code, 400)
        self.t.refresh_from_db()
        self.assertIsNone(self.t.assignee)
        self.assertNotContains(self.client.get(self.t.get_absolute_url()), reverse("ticket_assign", args=[1]))

    def test_edit_form_logs_a_change_but_not_creation(self):
        self.client.post(reverse("ticket_new"), form_data(number="2", assignee=self.user.pk))
        self.assertEqual(list(Ticket.objects.get(number=2).log.filter(is_event=True).values_list("event", flat=True)), ["created"])
        ana = User.objects.create_user("ana", password="x-pass-12345", display_name="Ana")
        self.client.post(reverse("ticket_edit", args=[2]), form_data(number="2", assignee=ana.pk))
        self.assertEqual(list(Ticket.objects.get(number=2).log.filter(is_event=True).exclude(event="created").values_list("event", "event_data")),
                         [("assigned", {"name": "Ana"})])


class EventSentenceTests(Base):
    """Events read as plain sentences, in the language of whoever looks."""

    def test_sentences(self):
        t = make_ticket(1)
        e = WorkLogEntry.log_event(t, self.user, "status", status="awaiting_part")
        with translation.override("en"):
            self.assertEqual(e.display_text, "Result changed to **Awaiting part / material**")
            self.assertEqual(WorkLogEntry.sentence("status", {"status": "solved"}), "Ticket closed: **Solved**")
            self.assertEqual(WorkLogEntry.sentence("assigned", {"name": "Rui"}, "Ana"), "Assigned to **Rui**")
            self.assertEqual(WorkLogEntry.sentence("assigned", {"name": "Ana"}, "Ana"), "Took on the ticket")
            self.assertEqual(WorkLogEntry.sentence("unassigned", {"name": "Rui"}), "Rui is no longer the technician")
        with translation.override("pt"):
            self.assertEqual(e.display_text, "Resultado alterado para **A aguardar peça / material**")

    def test_old_entries_are_recognised(self):
        import importlib
        from django.apps import apps
        t = make_ticket(1)
        old = [WorkLogEntry.objects.create(ticket=t, author=self.user, is_event=True, text=x) for x in
               ("Result → **Solved**", "Resultado → **Pendente**", "Técnico → **Rui**",
                "Technician removed (was Rui)", "Ficha assinada anexada.", "Something else")]
        importlib.import_module("tickets.migrations.0003_work_log_events").forwards(apps, None)
        got = [(e.event, e.event_data) for e in WorkLogEntry.objects.filter(pk__in=[o.pk for o in old]).order_by("pk")]
        self.assertEqual(got, [("status", {"status": "solved"}), ("status", {"status": "pending"}),
                               ("assigned", {"name": "Rui"}), ("unassigned", {"name": "Rui"}),
                               ("signed_form", {}), ("", {})])


class PersonalDeviceTests(Base):
    def test_new_device_from_the_form_keeps_the_flag(self):
        self.client.post(reverse("ticket_new"), form_data(number="1", eq_kind="laptop", eq_brand="Acer", eq_personal="on"))
        t = Ticket.objects.get(number=1)
        self.assertTrue(t.eq_personal and t.equipment.personal)

    def test_linked_device_decides_and_the_typed_location_stays(self):
        e = Equipment.objects.create(kind="laptop", brand="Acer", personal=True, location="Cultura")
        self.client.post(reverse("ticket_new"), form_data(number="1", equipment_id=e.pk, eq_location="Auditório"))
        t = Ticket.objects.get(number=1)
        self.assertTrue(t.eq_personal)
        self.assertEqual(t.eq_location, "Auditório")
        e.refresh_from_db()
        self.assertEqual(e.location, "Cultura")

    def test_shown_on_the_ticket(self):
        make_ticket(1, eq_kind="laptop", eq_brand="Acer", eq_personal=True)
        self.assertContains(self.client.get(reverse("ticket_detail", args=[1])), '<span class="badge">pessoal</span>')


class AliasTests(Base):
    def test_device_filter_and_ticket_show_the_alias(self):
        e = Equipment.objects.create(kind="laptop", brand="Acme", model="Book 14", alias="Portátil do auditório")
        self.assertEqual(str(e), "Portátil do auditório")
        make_ticket(1, equipment=e, eq_brand="Acme", eq_model="Book 14")
        make_ticket(2, eq_brand="Other")
        tickets = self.client.get(reverse("ticket_list"), {"equipment": "auditório"}).context["tickets"]
        self.assertEqual([t.number for t in tickets], [1])
        self.assertContains(self.client.get(reverse("ticket_detail", args=[1])), "Portátil do auditório")

    def test_brand_and_model_apart_and_last_update(self):
        make_ticket(1, eq_brand="Acme", eq_model="Book 14")
        page = self.client.get(reverse("ticket_detail", args=[1]))
        html = page.content.decode()
        self.assertRegex(html, r"(?s)<dt><svg[^>]*>.*?</svg>\s*Marca</dt>")  # a field of its own, with its icon
        self.assertRegex(html, r"(?s)<dt><svg[^>]*>.*?</svg>\s*Modelo</dt>")
        self.assertContains(page, "Última atualização")


class SortAndPriorityTests(Base):
    def setUp(self):
        super().setUp()
        make_ticket(1, priority="low", req_name="Inês", status="solved", closed_at=timezone.now())
        make_ticket(2, priority="critical", req_name="ana")
        make_ticket(3, priority="normal", req_name="Hugo", status="pending")

    def numbers(self, **params):
        return [t.number for t in self.client.get(reverse("ticket_list"), params).context["tickets"]]

    def test_newest_first_by_default(self):
        self.assertEqual(self.numbers(), [3, 2, 1])

    def test_columns_sort_both_ways(self):
        self.assertEqual(self.numbers(sort="-priority"), [2, 3, 1])
        self.assertEqual(self.numbers(sort="priority"), [1, 3, 2])
        self.assertEqual(self.numbers(sort="requester"), [2, 3, 1])  # ana, Hugo, Inês: case ignored
        self.assertEqual(self.numbers(sort="result"), [2, 1, 3])  # no result yet, Solved, Pending
        self.assertEqual(self.numbers(sort="code"), [1, 2, 3])

    def test_unknown_sort_falls_back(self):
        self.assertEqual(self.numbers(sort="password"), [3, 2, 1])

    def test_priority_filter(self):
        self.assertEqual(self.numbers(priority="critical"), [2])
        self.assertEqual(self.numbers(priority="nonsense"), [3, 2, 1])

    def test_headings_say_how_the_list_is_sorted(self):
        r = self.client.get(reverse("ticket_list"), {"sort": "-priority"})
        self.assertContains(r, 'data-sort-col="priority" data-sort-first="-"\n    aria-sort="descending"')
        self.assertContains(r, 'data-sort-col="code" data-sort-first="-"\n    aria-sort="none"')


class PeekTests(Base):
    def test_preview_has_the_essentials(self):
        make_ticket(7, title="Impressora encrava", req_name="Rui", eq_brand="Acme", eq_model="Laser 1", priority="high")
        page = self.client.get(reverse("ticket_peek", args=[7]), HTTP_HX_REQUEST="true")
        self.assertTemplateUsed(page, "tickets/_peek.html")
        self.assertNotContains(page, "<html")
        for text in ("T-0007", "Impressora encrava", "Rui", "Laser 1", "Alta", "Última atualização"):
            self.assertContains(page, text)
        self.assertEqual(self.client.get(reverse("ticket_peek", args=[99])).status_code, 404)


class SeveralNumbersTests(Base):
    """A box with two numbers ("4009 / 4015") shows each with its own link and copy button."""

    def test_each_number_gets_its_own_copy_button(self):
        c = Collaborator.objects.create(name="Rita Gomes", phone_prefix="333")
        t = make_ticket(1, requester=c, req_phone="4009 / 4015", req_email="a@example.cv; b@example.cv")
        page = self.client.get(t.get_absolute_url())
        for wanted in ('data-copy="333 40 09"', 'data-copy="333 40 15"', 'tel:+2383334009', 'tel:+2383334015',
                       'data-copy="a@example.cv"', 'data-copy="b@example.cv"'):
            self.assertContains(page, wanted)
        self.assertNotContains(page, 'data-copy="4009 / 4015"')

    def test_saving_the_contact_from_the_ticket_files_each_number(self):
        self.client.post(reverse("ticket_new"), form_data(number="1", req_phone="4009 / 4015"))
        c = Ticket.objects.get(number=1).requester
        self.assertEqual(sorted(p.number for p in c.phones.all()), ["4009", "4015"])
        self.assertEqual(c.primary_phone.number, "4009")

    def test_split(self):
        from common import phones

        self.assertEqual(phones.split("4009 / 4015"), ["4009", "4015"])
        self.assertEqual(phones.split("4009, 991 23 45 ou 4015"), ["4009", "991 23 45", "4015"])
        self.assertEqual(phones.split("(+238) 991 23 45"), ["(+238) 991 23 45"])
        self.assertEqual(phones.split(""), [])

    def test_a_contact_phone_row_holds_one_number(self):
        from contacts.forms import PhoneForm

        self.assertFalse(PhoneForm({"kind": "extension", "number": "4009/4015"}).is_valid())
        self.assertTrue(PhoneForm({"kind": "extension", "number": "4009"}).is_valid())


class SolvesLinkTests(Base):
    """“Solves T-0014” closes T-0014 as solved, back-dated to the solving ticket's closing."""

    def link(self, frm, to, kind="solves"):
        return self.client.post(reverse("ticket_add_link", args=[frm]), {"kind": kind, "other": f"T-{to:04d}"})

    def test_it_closes_an_open_ticket_with_the_solvers_dates(self):
        when = timezone.now() - timedelta(days=3)
        solver = make_ticket(20, status="solved", closed_at=when, end_date=when.date())
        make_ticket(14)
        self.link(20, 14)
        other = Ticket.objects.get(number=14)
        self.assertTrue(other.is_closed)
        self.assertEqual((other.status, other.closed_at, other.end_date), ("solved", when, when.date()))
        self.assertTrue(other.log.filter(event="solved_by", event_data__code=solver.code).exists())
        self.assertTrue(TicketLink.objects.filter(from_ticket=solver, to_ticket=other, kind="solves").exists())

    def test_an_open_solver_closes_it_today(self):
        make_ticket(20)
        make_ticket(14)
        self.link(20, 14)
        other = Ticket.objects.get(number=14)
        self.assertTrue(other.is_closed)
        self.assertLess(timezone.now() - other.closed_at, timedelta(minutes=1))

    def test_a_closed_ticket_is_only_linked(self):
        when = timezone.now() - timedelta(days=9)
        make_ticket(20, status="solved", closed_at=timezone.now())
        make_ticket(14, status="unsolved", closed_at=when)
        self.link(20, 14)
        other = Ticket.objects.get(number=14)
        self.assertEqual((other.status, other.closed_at), ("unsolved", when))
        self.assertFalse(other.log.filter(event="solved_by").exists())

    def test_other_kinds_leave_it_open(self):
        make_ticket(20)
        make_ticket(14)
        self.link(20, 14, kind="related")
        self.assertFalse(Ticket.objects.get(number=14).is_closed)

    def test_the_form_asks_first(self):
        make_ticket(20)
        page = self.client.get(reverse("ticket_detail", args=[20]))
        self.assertContains(page, 'data-confirm-when="kind=solves"')
        self.assertContains(page, 'value="solves"')


class AttachFilesTests(Base):
    """§6: a box per kind sends the chosen files at once; the list opens each file in the viewer."""

    def test_several_files_at_once_and_the_viewer_hooks(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        t = make_ticket(1)
        r = self.client.post(reverse("ticket_upload", args=[1]), {"kind": "file", "file": [
            SimpleUploadedFile("a.txt", b"one", "text/plain"), SimpleUploadedFile("b.pdf", b"%PDF-1.4 two", "application/pdf")]})
        self.assertRedirects(r, t.get_absolute_url() + "#files", fetch_redirect_response=False)
        self.assertEqual(t.attachments.count(), 2)
        page = self.client.get(t.get_absolute_url())
        self.assertContains(page, "data-view-group")
        self.assertContains(page, 'data-type="application/pdf"')
        self.assertContains(page, "?download=1")
        self.assertContains(page, "data-attach", count=2)

    def test_the_section_says_what_it_takes(self):
        page = self.client.get(make_ticket(1).get_absolute_url())
        self.assertContains(page, "A ficha assinada e os outros ficheiros do ticket")
        closed = self.client.get(make_ticket(2, status="solved", closed_at=timezone.now()).get_absolute_url())
        self.assertContains(closed, "só se pode juntar a ficha assinada")

    def test_a_closed_ticket_offers_only_the_signed_form(self):
        t = make_ticket(1, status="solved", closed_at=timezone.now())
        page = self.client.get(t.get_absolute_url())
        self.assertContains(page, "data-attach", count=1)
        self.assertContains(page, 'name="kind" value="signed_form"')

    def test_too_large_files_are_named(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        t = make_ticket(1)
        with self.settings(UPLOAD_MAX_BYTES=4):
            r = self.client.post(reverse("ticket_upload", args=[1]), {"kind": "file", "file": SimpleUploadedFile("huge.txt", b"x" * 9)}, follow=True)
        self.assertContains(r, "huge.txt")
        self.assertEqual(t.attachments.count(), 0)



class FileGroupTests(Base):
    """Several files at once can go as a group, numbered "file 1 of 3"; files and groups can carry a tag."""

    def upload(self, number, names, **extra):
        from django.core.files.uploadedfile import SimpleUploadedFile

        files = [SimpleUploadedFile(n, n.encode(), "text/plain") for n in names]
        return self.client.post(reverse("ticket_upload", args=[number]), {"kind": "file", "file": files, **extra}, follow=True)

    def test_as_a_group_numbered_in_order(self):
        from common.models import FileGroup

        t = make_ticket(1)
        r = self.upload(1, ["c.txt", "a.txt", "b.txt"], grouped="1")
        self.assertContains(r, "3 ficheiros anexados como um grupo")
        group = FileGroup.objects.get(ticket=t)
        self.assertEqual([a.original_name for a in group.files.order_by("position")], ["c.txt", "a.txt", "b.txt"])
        self.assertContains(r, "Grupo de 3 ficheiros")
        for n in (1, 2, 3):
            self.assertContains(r, f"Ficheiro {n} de 3", count=1)  # for the viewer
            self.assertContains(r, f"data-row-of>{n} de 3<", count=1)  # in the row, before the name

    def test_one_by_one_and_one_file_never_groups(self):
        from common.models import FileGroup

        make_ticket(1)
        self.upload(1, ["a.txt", "b.txt"], grouped="0")
        self.upload(1, ["c.txt"], grouped="1")
        self.assertFalse(FileGroup.objects.exists())

    def test_a_new_tag_on_upload_goes_on_the_group(self):
        from common.models import FileGroup, FileTag

        make_ticket(1)
        self.upload(1, ["a.txt", "b.txt"], grouped="1", tag="new", tag_name="  Antes   da reparação ", tag_hue="200")
        tag = FileTag.objects.get()
        self.assertEqual((tag.name, tag.hue), ("Antes da reparação", 200))
        self.assertEqual(FileGroup.objects.get().tag, tag)
        self.assertFalse(Attachment.objects.filter(tag__isnull=False).exists())
        # One by one, each file gets it; the same name (in any case) is the same tag.
        self.upload(1, ["c.txt", "d.txt"], grouped="0", tag="new", tag_name="antes DA reparação")
        self.assertEqual(FileTag.objects.count(), 1)
        self.assertEqual(Attachment.objects.filter(tag=tag).count(), 2)

    def test_tag_a_file_change_it_and_take_it_off(self):
        from common.models import FileTag

        t = make_ticket(1)
        self.upload(1, ["fatura.pdf"])
        a = t.attachments.get()
        url = reverse("ticket_edit_files", args=[1])
        self.client.post(url, {"target": f"file-{a.pk}", "tag": "new", "tag_name": "Fatura", "tag_hue": "40"})
        a.refresh_from_db()
        self.assertEqual(a.tag.name, "Fatura")
        page = self.client.get(t.get_absolute_url())
        self.assertContains(page, 'class="badge badge-tag" style="--tag-h: 40"')
        other = FileTag.objects.create(name="Garantia", hue=300)
        self.client.post(url, {"target": f"file-{a.pk}", "tag": str(other.pk)})
        a.refresh_from_db()
        self.assertEqual(a.tag, other)
        self.client.post(url, {"target": f"file-{a.pk}", "tag": ""})
        a.refresh_from_db()
        self.assertIsNone(a.tag)
        # A new tag needs a name.
        r = self.client.post(url, {"target": f"file-{a.pk}", "tag": "new", "tag_name": " "}, follow=True)
        self.assertContains(r, "Escreva um nome para a etiqueta nova")

    def test_files_of_another_ticket_are_refused(self):
        make_ticket(1)
        make_ticket(2)
        self.upload(2, ["x.txt"])
        a = Attachment.objects.get()
        r = self.client.post(reverse("ticket_edit_files", args=[1]), {"target": f"file-{a.pk}", "tag": ""})
        self.assertEqual(r.status_code, 404)

    def test_separate_and_remove(self):
        from common.models import FileGroup, FileTag

        t = make_ticket(1)
        self.upload(1, ["a.txt", "b.txt", "c.txt"], grouped="1", tag="new", tag_name="Fotos")
        group = FileGroup.objects.get()
        first = group.files.order_by("position").first()
        self.client.post(reverse("ticket_delete_file", args=[1, first.pk]))
        page = self.client.get(t.get_absolute_url())
        self.assertContains(page, "data-row-of>2 de 2<", count=1)  # numbered again
        self.client.post(reverse("ticket_ungroup_files", args=[1, group.pk]))
        self.assertFalse(FileGroup.objects.exists())
        self.assertEqual(set(t.attachments.values_list("tag__name", flat=True)), {"Fotos"})  # the tag stays, on each
        for a in t.attachments.all():
            self.client.post(reverse("ticket_delete_file", args=[1, a.pk]))
        self.assertTrue(FileTag.objects.filter(name="Fotos").exists())

    def test_a_group_goes_when_its_last_file_does(self):
        from common.models import FileGroup

        make_ticket(1)
        self.upload(1, ["a.txt", "b.txt"], grouped="1")
        for a in Attachment.objects.all():
            self.client.post(reverse("ticket_delete_file", args=[1, a.pk]))
        self.assertFalse(FileGroup.objects.exists())

    def test_new_tags_get_far_apart_colours(self):
        from common.models import FileTag

        hues = []
        for name in "abcdef":
            hues.append(FileTag.named(name).hue)
        taken = hues + [FileTag.SIGNED_HUE]
        gaps = [min(abs(a - b) % 360, 360 - abs(a - b) % 360) for i, a in enumerate(taken) for b in taken[i + 1:]]
        self.assertGreaterEqual(min(gaps), 20, hues)


class ChangedSinceTests(Base):
    """A past ticket keeps what it recorded; the page marks what the contact or device says now."""

    def setUp(self):
        super().setUp()
        self.c = Collaborator.objects.create(name="Rita Gomes", department="Cultura", phone_prefix="333")
        self.c.phones.create(kind="extension", number="4009", primary=True)
        self.c.phones.create(kind="extension", number="4015")
        self.e = Equipment.objects.create(kind="desktop", brand="Dell", model="Vostro", asset_code="CMS-1")
        self.t = make_ticket(1, status="solved", closed_at=timezone.now())
        self.t.copy_requester(self.c)
        self.t.copy_equipment(self.e)
        self.t.req_phone = "4009 / 4015"
        self.t.save()

    def test_nothing_changed_right_after_copying(self):
        self.assertEqual(self.t.changes(), {})
        self.assertNotContains(self.client.get(self.t.get_absolute_url()), "data-changed-bar")

    def test_edits_after_closing_are_marked_and_the_original_kept(self):
        self.c.department = "Ação Social"
        self.c.save()
        self.c.phones.filter(number="4015").delete()
        self.c.phones.filter(number="4009").update(number="4021")
        self.e.model = "OptiPlex"
        self.e.personal = True
        self.e.save()
        self.t.refresh_from_db()
        ch = self.t.changes()
        self.assertEqual(set(ch), {"req_department", "req_phone", "eq_model", "eq_personal"})
        self.assertEqual((ch["req_department"]["orig"], ch["req_department"]["now"]), ("Cultura", "Ação Social"))
        self.assertEqual(self.t.req_department, "Cultura")
        page = self.client.get(self.t.get_absolute_url())
        self.assertContains(page, "data-changed-bar")
        self.assertContains(page, 'class="changed-orig badge-changed"', count=4)
        self.assertContains(page, "Ação Social")
        # The other value shows in place, from the clock beside it: no hint.
        self.assertContains(page, "data-changed-peek", count=4)
        self.assertNotContains(page, 'data-tip="Agora:')
        self.assertContains(page, "Agora Ação Social · Neste ticket Cultura")  # the clock's name, for screen readers
        # The notice comes before the form, with a switch rather than two buttons.
        html = page.content.decode()
        self.assertLess(html.index("data-changed-bar"), html.index('class="ficha"'))
        self.assertIn('role="switch" class="switch" name="changed-show"', html)
        self.assertNotIn('type="radio" name="changed-show"', html)

    def test_tickets_without_links_have_no_changes(self):
        t = make_ticket(2)
        self.assertEqual(t.changes(), {})


class StatusLogTests(Base):
    """The work log says what the result was before and what it became."""

    def test_a_change_names_both_results(self):
        from .views import apply_status

        t = make_ticket(1, status="partial")
        apply_status(t, "pending", self.user)
        apply_status(t, "solved", self.user)
        with translation.override("en"):
            texts = [e.display_text for e in t.log.filter(event="status").order_by("created_at", "id")]
        self.assertEqual(texts, ["Result changed: **Partially solved** → **Pending**",
                                 "Ticket closed: **Pending** → **Solved**"])

    def test_older_entries_keep_their_wording(self):
        with translation.override("en"):
            self.assertEqual(WorkLogEntry.sentence("status", {"status": "pending"}), "Result changed to **Pending**")
            self.assertEqual(WorkLogEntry.sentence("status", {"status": "pending", "previous": ""}), "Result set to **Pending**")
            self.assertEqual(WorkLogEntry.sentence("status", {"status": "", "previous": "partial"}), "Result cleared (was **Partially solved**)")

    def test_past_entries_are_filled_in(self):
        from importlib import import_module

        from django.apps import apps

        t = make_ticket(1)
        WorkLogEntry.objects.create(ticket=t, is_event=True, event="status", event_data={"status": "partial"}, text="x",
                                    created_at=t.created_at)
        later = WorkLogEntry.objects.create(ticket=t, is_event=True, event="status", event_data={"status": "solved"}, text="x",
                                            created_at=t.created_at + timedelta(days=2))
        import_module("tickets.migrations.0006_status_log_previous").fill_previous(apps, None)
        later.refresh_from_db()
        self.assertEqual(later.event_data["previous"], "partial")
        self.assertEqual(t.log.order_by("created_at").first().event_data["previous"], "")


class FileOrderNamesTests(Base):
    """Files can be put in any order, renamed (the original name stays), described, and when several are attached
    at once some can go in one group, some in another, the rest on their own."""

    def upload(self, number, names, **extra):
        from django.core.files.uploadedfile import SimpleUploadedFile

        files = [SimpleUploadedFile(n, n.encode(), "text/plain") for n in names]
        return self.client.post(reverse("ticket_upload", args=[number]), {"kind": "file", "file": files, **extra}, follow=True)

    def test_mixed_groups_names_and_descriptions(self):
        from common.models import FileGroup

        t = make_ticket(1)
        r = self.upload(1, ["a.txt", "b.txt", "c.txt", "d.txt", "e.txt"], group=["1", "2", "1", "", "2"],
                        name=["Primeira", "", "", "", "Quinta"], description=["", "", "Vista de lado", "", ""])
        self.assertContains(r, "5 ficheiros anexados.")
        self.assertEqual(FileGroup.objects.filter(ticket=t).count(), 2)
        a = Attachment.objects.get(original_name="a.txt")
        self.assertEqual((a.name, a.original_name), ("Primeira.txt", "a.txt"))
        self.assertEqual([f.original_name for f in a.group.files.order_by("position")], ["a.txt", "c.txt"])
        self.assertEqual(Attachment.objects.get(original_name="c.txt").description, "Vista de lado")
        self.assertIsNone(Attachment.objects.get(original_name="d.txt").group)
        self.assertContains(r, "Vista de lado")
        # A "group" of one is a single file.
        self.upload(1, ["x.txt", "y.txt"], group=["3", ""])
        self.assertEqual(FileGroup.objects.count(), 2)

    def test_new_uploads_go_on_top_in_the_order_chosen(self):
        make_ticket(1)
        self.upload(1, ["old.txt"])
        r = self.upload(1, ["n1.txt", "n2.txt"], group=["", ""])
        names = [i["file"].original_name for i in r.context["file_items"]]
        self.assertEqual(names, ["n1.txt", "n2.txt", "old.txt"])

    def test_the_order_is_saved(self):
        t = make_ticket(1)
        self.upload(1, ["a.txt", "b.txt", "c.txt"], grouped="1")
        self.upload(1, ["d.txt"])
        group = t.file_groups.get()
        d = Attachment.objects.get(original_name="d.txt")
        a, b, c = group.files.order_by("position")
        r = self.client.post(reverse("ticket_order_files", args=[1]),
                             {"item": [f"group-{group.pk}", f"file-{d.pk}"], "in": [f"{group.pk}:{c.pk}", f"{group.pk}:{a.pk}", f"{group.pk}:{b.pk}"]})
        self.assertEqual(r.status_code, 204)
        r = self.client.get(t.get_absolute_url())
        items = r.context["file_items"]
        self.assertEqual(items[0]["group"], group)
        self.assertEqual([f.original_name for f in items[0]["files"]], ["c.txt", "a.txt", "b.txt"])
        self.assertEqual(items[1]["file"], d)

    def test_rename_keeps_the_extension_and_the_original(self):
        make_ticket(1)
        self.upload(1, ["relatorio.pdf"])
        a = Attachment.objects.get()
        self.client.post(reverse("ticket_edit_files", args=[1]),
                         {"target": f"file-{a.pk}", "name": "Página de estado.exe", "description": " Impressa a 22/12 ", "tag": ""})
        a.refresh_from_db()
        self.assertEqual((a.name, a.original_name, a.description), ("Página de estado.exe.pdf", "relatorio.pdf", "Impressa a 22/12"))
        # Empty or the same name again: back to the original.
        self.client.post(reverse("ticket_edit_files", args=[1]), {"target": f"file-{a.pk}", "name": " ", "tag": ""})
        a.refresh_from_db()
        self.assertEqual((a.display_name, a.name), ("", "relatorio.pdf"))
        # Downloads use the name it was given.
        a.rename("Estado")
        a.save()
        r = self.client.get(a.url + "?download=1")
        self.assertIn("Estado.pdf", r["Content-Disposition"])

    def test_more_info(self):
        make_ticket(1)
        self.upload(1, ["notas.txt"])
        a = Attachment.objects.get()
        a.rename("Notas da visita")
        a.description = "Antes de abrir o PC"
        a.save()
        info = self.client.get(reverse("attachment_info", args=[a.pk])).json()
        self.assertEqual((info["name"], info["description"]), ("Notas da visita.txt", "Antes de abrir o PC"))
        rows = dict(info["rows"])
        self.assertEqual(rows["Nome original"], "notas.txt")
        self.assertIn("T-0001", rows["Ticket"])
        self.assertIn("Anexado", rows)

    def test_picture_and_pdf_details(self):
        import io

        from PIL import Image

        from common.models import file_meta

        buf = io.BytesIO()
        Image.new("RGB", (40, 30)).save(buf, "PNG")
        self.assertEqual({k: file_meta(buf.getvalue(), "image/png")[k] for k in ("width", "height")}, {"width": 40, "height": 30})
        pdf = b"%PDF-1.4\n1 0 obj<</Type /Pages /Count 2>>\n2 0 obj<</Type /Page>>\n3 0 obj<</Type/Page>>\n<</Producer (NAPS2) /CreationDate (D:20261222094200)>>"
        meta = file_meta(pdf, "application/pdf")
        self.assertEqual((meta["pages"], meta["producer"], meta["created"]), (2, "NAPS2", "20261222094200"))
        meta = file_meta(b"%PDF-1.4\n<</Producer (Lib 1.5 \\(https://example.org/lib\\)) /Title (Report (draft))>>", "application/pdf")
        self.assertEqual((meta["producer"], meta["title"]), ("Lib 1.5 (https://example.org/lib)", "Report (draft)"))


class LinkBadgeTests(Base):
    """Linked tickets show at the top of a ticket, each kind with its own icon, read the right way from each side."""

    def test_badges_on_both_tickets(self):
        from tickets.models import TicketLink

        a, b = make_ticket(1), make_ticket(2)
        TicketLink.objects.create(from_ticket=b, to_ticket=a, kind="solves")
        r = self.client.get(b.get_absolute_url())
        self.assertContains(r, 'class="link-chips')
        self.assertContains(r, "link-icon link-solves", count=3)  # the badge, the list, the select
        r = self.client.get(a.get_absolute_url())
        self.assertContains(r, "Resolvido por")
        self.assertContains(r, "T-0002")


class CreditsTests(Base):
    def test_credits(self):
        r = self.client.get(reverse("credits"))
        self.assertContains(r, "https://github.com/badjuice")
        self.assertContains(r, "https://badjuice.github.io/")
        self.assertContains(r, "GNU General Public License")


class GroupNameTests(Base):
    """A group can have a name, given when the files are attached or later; without one it is "Group of N files"."""

    def test_named_on_upload_and_renamed(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from common.models import FileGroup

        t = make_ticket(1)
        files = [SimpleUploadedFile(n, n.encode(), "text/plain") for n in ("a.txt", "b.txt", "c.txt", "d.txt")]
        r = self.client.post(reverse("ticket_upload", args=[1]), {"kind": "file", "file": files, "group": ["1", "1", "2", "2"],
                             "group_name": ["1:  Fotos   da avaria ", "2:"]}, follow=True)
        named, unnamed = FileGroup.objects.get(name="Fotos da avaria"), FileGroup.objects.get(name="")
        self.assertContains(r, "Fotos da avaria")
        self.assertContains(r, "Grupo de 2 ficheiros")
        self.client.post(reverse("ticket_edit_files", args=[1]), {"target": f"group-{unnamed.pk}", "name": "Relatórios", "tag": ""})
        unnamed.refresh_from_db()
        self.assertEqual(unnamed.name, "Relatórios")
        a = named.files.order_by("position").first()
        rows = dict(self.client.get(reverse("attachment_info", args=[a.pk])).json()["rows"])
        self.assertEqual(rows["Grupo"], "Grupo 1 · Fotos da avaria · Ficheiro 1 de 2")
        self.assertEqual(t.file_groups.count(), 2)


class UploadedNameTests(Base):
    def test_a_picture_made_webp_keeps_the_name_it_came_with(self):
        import io

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        make_ticket(1)
        buf = io.BytesIO()
        Image.new("RGB", (300, 200), "white").save(buf, "PNG")
        self.client.post(reverse("ticket_upload", args=[1]), {"kind": "file", "file": SimpleUploadedFile("Foto 1.png", buf.getvalue(), "image/png")})
        a = Attachment.objects.get()
        self.assertEqual(a.original_name, "Foto 1.webp")
        rows = dict(self.client.get(reverse("attachment_info", args=[a.pk])).json()["rows"])
        self.assertEqual(rows["Nome original"], "Foto 1.png")


class HelperTests(Base):
    """Other technicians who took part: picked or typed in the form, shown in §1 and on their contact, searchable,
    never on the printed form."""

    def test_named_in_the_form(self):
        from contacts.models import Collaborator

        known = Collaborator.objects.create(name="Rui Estagiário", role="Técnico estagiário", department="Gabinete de Informática")
        data = form_data(helper=["rui estagiário", "  Ana   Nova ", "Ana Nova"])
        self.client.post(reverse("ticket_new"), data)
        t = Ticket.objects.get()
        self.assertEqual(sorted(c.name for c in t.helpers.all()), ["Ana Nova", "Rui Estagiário"])
        self.assertIn(known, t.helpers.all())
        self.assertEqual(Collaborator.objects.get(name="Ana Nova").department, "Gabinete de Informática")
        page = self.client.get(t.get_absolute_url())
        self.assertContains(page, "Também interveio")
        self.assertContains(page, known.get_absolute_url())
        self.assertNotContains(self.client.get(reverse("ticket_print", args=[t.number])), "Ana Nova")
        self.assertContains(self.client.get(known.get_absolute_url()), "Também interveio em")
        r = self.client.get(reverse("ticket_list"), {"q": "Nova"})
        self.assertEqual(list(r.context["tickets"]), [t])

    def test_the_edit_form_keeps_and_clears_them(self):
        from contacts.models import Collaborator

        t = make_ticket(1)
        t.helpers.add(Collaborator.objects.create(name="Rui"))
        page = self.client.get(reverse("ticket_edit", args=[1]))
        self.assertContains(page, 'name="helper" value="Rui"')


class FilesPolishTests(Base):
    """§6: groups numbered "Group 2 · File 1 of 3", separating asks first, search and view tools, the right tooltip."""

    def test_group_numbers_confirm_and_tools(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        make_ticket(1)
        files = [SimpleUploadedFile(n, n.encode(), "text/plain") for n in ("a.txt", "b.txt", "c.txt", "d.txt", "e.txt")]
        self.client.post(reverse("ticket_upload", args=[1]), {"kind": "file", "file": files, "group": ["1", "1", "", "2", "2"],
                         "group_name": ["1:Fotos", "2:"]})
        page = self.client.get(reverse("ticket_detail", args=[1])).content.decode()
        self.assertIn("Grupo 1 · Ficheiro 2 de 2", page)  # in the viewer's line
        self.assertIn(">Grupo 2</span>", page)
        self.assertIn("Separar o grupo “Fotos”? Os seus 2 ficheiros ficam soltos", page)
        self.assertIn("data-file-search", page)
        self.assertNotIn('title="Abrir o ficheiro"', page)  # no hint on every file: it got in the way
        self.assertNotIn('title="Abertos"', page)
        self.assertIn('data-row-of>2 de 2</span><span class="file-name', page)  # "2 of 2", before the name
        self.assertIn("data-collapse-all", page)  # "Collapse all", only with groups
        self.assertIn('style="--g-h: 210"', page)  # each group in its own colour, by number
        self.assertIn('style="--g-h: 30"', page)
        # On a phone, a bar jumps to the form, the files (5) and the work log.
        self.assertIn('class="jump-bar lg:hidden"', page)
        self.assertRegex(page, r'(?s)href="#files">.*?Ficheiros <span class="tabular-nums text-muted-foreground">5</span>')


class ThumbnailTests(Base):
    """The first page of a PDF as a small picture, for the hover preview (common/previews.py)."""

    def test_thumbnail_endpoint(self):
        from unittest import mock

        from django.core.files.uploadedfile import SimpleUploadedFile

        from common import previews
        from common.models import Attachment

        make_ticket(1)
        with mock.patch.object(previews, "warm"):
            self.client.post(reverse("ticket_upload", args=[1]), {"kind": "file", "file": [SimpleUploadedFile("r.pdf", b"%PDF-1.4 x", "application/pdf")]})
        att = Attachment.objects.get()
        with mock.patch.object(previews, "available", return_value=True):
            self.assertEqual(att.thumb_url, f"/files/a/{att.pk}/thumb/")
        with mock.patch.object(previews, "thumbnail", return_value=None):
            self.assertEqual(self.client.get(f"/files/a/{att.pk}/thumb/").status_code, 404)
        self.client.logout()
        self.assertNotEqual(self.client.get(f"/files/a/{att.pk}/thumb/").status_code, 200)


class HonoraryAccessTests(TestCase):
    """Honorary access (accounts/access.py): sees and adds, changes and deletes nothing."""

    def setUp(self):
        self.guest = User.objects.create_user("guest", password="x-pass-12345", display_name="Rui Tavares",
                                              may_change=False, may_delete=False)
        self.client.force_login(self.guest)
        self.t = make_ticket(1, status="pending")

    def test_sees_and_adds(self):
        page = self.client.get(reverse("ticket_detail", args=[1])).content.decode()
        self.assertNotIn(reverse("ticket_edit", args=[1]), page)
        self.assertNotIn(reverse("ticket_status", args=[1]), page)
        self.assertIn("read-only", page)
        r = self.client.post(reverse("ticket_add_log", args=[1]), {"text": "Visto no local"})
        self.assertEqual(self.t.log.filter(text="Visto no local").count(), 1)
        self.client.post(reverse("ticket_new"), form_data(number="2"))
        self.assertTrue(Ticket.objects.filter(number=2).exists())
        r = self.client.post(reverse("preferences"), {"language": "pt"}, follow=True)  # its own account: let through
        self.assertNotIn("não pode alterar", r.content.decode())

    def test_changes_nothing(self):
        r = self.client.post(reverse("ticket_status", args=[1]), {"status": "solved"}, HTTP_REFERER="/tickets/1/")
        self.assertRedirects(r, "/tickets/1/", fetch_redirect_response=False)
        self.t.refresh_from_db()
        self.assertEqual(self.t.status, "pending")
        self.assertIn("não pode alterar o que já existe", self.client.get("/tickets/1/").content.decode())
        self.assertEqual(self.client.get(reverse("ticket_edit", args=[1])).status_code, 302)
        r = self.client.post(reverse("ticket_assign", args=[1]), {"assignee": self.guest.pk}, HTTP_HX_REQUEST="true", HTTP_REFERER="/tickets/1/")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r["HX-Redirect"], "/tickets/1/")
        for name in ("data_clear", "snapshot_download", "data_import"):
            self.client.post(reverse(name), {"confirm": "APAGAR", "password": "x-pass-12345"})
        self.assertTrue(Ticket.objects.filter(number=1).exists())
        page = self.client.get(reverse("data")).content.decode()
        self.assertNotIn(reverse("data_clear"), page)
        self.assertNotIn(reverse("snapshot_download"), page)

    def test_full_access_is_unchanged(self):
        full = User.objects.create_user("tech", password="x-pass-12345", display_name="Tech")
        self.client.force_login(full)
        self.client.post(reverse("ticket_status", args=[1]), {"status": "awaiting_part"})
        self.t.refresh_from_db()
        self.assertEqual(self.t.status, "awaiting_part")

    def test_the_list_names_real_addresses(self):
        from django.urls import reverse as rev, NoReverseMatch
        from accounts.access import ADDS, ALWAYS, DELETES, EVERYTHING, OPEN_TO_ADD, OPEN_TO_CHANGE
        from django.urls import get_resolver
        names = {k for k in get_resolver().reverse_dict.keys() if isinstance(k, str)}
        self.assertFalse((ADDS | ALWAYS | DELETES | EVERYTHING | OPEN_TO_ADD | OPEN_TO_CHANGE) - names)

    def test_each_switch_on_its_own(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        tech = User.objects.create_user("tech", password="x-pass-12345", display_name="Rita Gomes", may_add=False, may_change=False)
        self.client.force_login(tech)  # may delete, nothing else
        self.client.post(reverse("ticket_add_log", args=[1]), {"text": "Não"})
        self.assertFalse(self.t.log.filter(text="Não").exists())
        tech.may_add = True
        tech.save()
        self.client.post(reverse("ticket_upload", args=[1]), {"kind": "file", "file": [SimpleUploadedFile("a.txt", b"a", "text/plain")]})
        att = self.t.attachments.get()
        page = self.client.get(reverse("ticket_detail", args=[1])).content.decode()
        self.assertIn(reverse("ticket_delete_file", args=[1, att.pk]), page)
        self.client.post(reverse("ticket_delete_file", args=[1, att.pk]))
        self.assertFalse(self.t.attachments.exists())
        tech.may_delete = False
        tech.save()
        self.client.post(reverse("ticket_upload", args=[1]), {"kind": "file", "file": [SimpleUploadedFile("b.txt", b"b", "text/plain")]})
        att = self.t.attachments.get()
        self.assertNotIn(reverse("ticket_delete_file", args=[1, att.pk]), self.client.get(reverse("ticket_detail", args=[1])).content.decode())
        r = self.client.post(reverse("ticket_delete_file", args=[1, att.pk]), follow=True)
        self.assertTrue(self.t.attachments.exists())
        self.assertIn("não pode apagar nem arquivar", r.content.decode())


class LinkKindsTests(Base):
    def test_solves_keeps_the_follow_up_link(self):
        make_ticket(1)
        make_ticket(2)
        self.client.post(reverse("ticket_add_link", args=[2]), {"kind": "follow_up", "other": "T-0001"})
        self.client.post(reverse("ticket_add_link", args=[2]), {"kind": "solves", "other": "T-0001"})
        kinds = sorted(TicketLink.objects.filter(from_ticket__number=2, to_ticket__number=1).values_list("kind", flat=True))
        self.assertEqual(kinds, ["follow_up", "solves"])
        self.assertTrue(Ticket.objects.get(number=1).is_closed)
        self.client.post(reverse("ticket_add_link", args=[2]), {"kind": "follow_up", "other": "T-0001"})  # twice: still one
        self.assertEqual(TicketLink.objects.filter(from_ticket__number=2, kind="follow_up").count(), 1)


class WorkLogEventsTests(Base):
    """Changes show in the work log by themselves, each with its own icon and colour."""

    def events(self, number):
        return list(WorkLogEntry.objects.filter(ticket__number=number, is_event=True).order_by("id"))

    def test_field_edits_with_before_and_after(self):
        t = make_ticket(1, priority="normal", description="Antes")
        data = form_data(number="1", title="Outro título", priority="high", description="Depois")
        self.client.post(reverse("ticket_edit", args=[1]), data)
        e = [x for x in self.events(1) if x.event == "edited"][0]
        text = e.display_text
        self.assertIn("**Resumo**: Ticket 1 → Outro título", text)
        self.assertIn("**Prioridade**: Normal → Alta", text)
        self.assertIn("**Descrição do problema / solicitação**", text)  # long: named only
        self.assertNotIn("Antes", text)
        self.assertEqual(e.style["tone"], "edit")
        page = self.client.get(reverse("ticket_detail", args=[1])).content.decode()
        self.assertIn('class="log-auto tone-edit"', page)
        self.assertIn("data-log-only-own", page)

    def test_links_on_both_tickets_and_removal(self):
        make_ticket(1)
        make_ticket(2)
        self.client.post(reverse("ticket_add_link", args=[2]), {"kind": "follow_up", "other": "T-0001"})
        self.assertIn("Seguimento de **T-0001**", self.events(2)[-1].display_text)
        self.assertEqual(self.events(1)[-1].event, "linked")
        link = TicketLink.objects.get()
        self.client.post(reverse("ticket_remove_link", args=[2, link.pk]))
        self.assertEqual(self.events(2)[-1].event, "unlinked")
        self.assertEqual(self.events(1)[-1].event, "unlinked")

    def test_files_and_new_ticket(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.post(reverse("ticket_new"), form_data(number="3"))
        self.assertEqual(self.events(3)[0].event, "created")
        self.client.post(reverse("ticket_upload", args=[3]), {"kind": "file", "file": [SimpleUploadedFile("a.txt", b"a", "text/plain")]})
        e = self.events(3)[-1]
        self.assertEqual((e.event, e.event_data["names"]), ("files_added", ["a.txt"]))
        att = Ticket.objects.get(number=3).attachments.get()
        self.client.post(reverse("ticket_delete_file", args=[3, att.pk]))
        self.assertEqual(self.events(3)[-1].event, "file_removed")
        self.assertEqual(self.events(3)[-1].style, {"icon": "trash", "tone": "file"})


class OverviewTests(Base):
    def test_overview_counts_and_periods(self):
        now = timezone.now()
        make_ticket(1, category="printing", req_department="Finanças", eq_kind="printer", opened_at=now - timedelta(days=3))
        t = make_ticket(2, category="network", opened_at=now - timedelta(days=10))
        t.status, t.closed_at, t.closed_by = "solved", now - timedelta(days=9), self.user
        t.save()
        make_ticket(3, opened_at=now - timedelta(days=400))
        page = self.client.get(reverse("overview") + "?p=30d").content.decode()
        self.assertIn("Visão geral", page)
        self.assertIn("Finanças", page)
        self.assertIn("Impressão", page)
        self.assertIn('class="series s-1"', page)
        from tickets import stats
        data = stats.overview("30d")
        self.assertEqual((data["kpis"]["opened"], data["kpis"]["closed"], data["kpis"]["open_now"], data["kpis"]["solved_pct"]), (2, 1, 2, 100))
        self.assertEqual(sum(s["opened"] for s in data["series"]), 2)
        self.assertEqual(stats.overview("all")["kpis"]["opened"], 3)
        self.assertEqual(self.client.get(reverse("overview") + "?p=nonsense").status_code, 200)

    def test_viewers_see_it(self):
        self.user.may_add = self.user.may_change = self.user.may_delete = False
        self.user.save()
        self.assertEqual(self.client.get(reverse("overview")).status_code, 200)
