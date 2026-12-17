"""Fill the database with fictional sample data (same data as the React proof of concept)."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Collaborator, Equipment, Technician, Ticket, WorkLogEntry


class Command(BaseCommand):
    help = "Replace all data with fictional sample data."

    def handle(self, *args, **options):
        for model in (WorkLogEntry, Ticket, Equipment, Collaborator, Technician):
            model.objects.all().delete()

        now = timezone.now()
        ago = lambda days, hours=0: now - timedelta(days=days, hours=hours)  # noqa: E731

        me = Technician.objects.create(name="Ana Lopes", email="ana.lopes@example.cv")
        rui = Technician.objects.create(name="Rui Monteiro", email="rui.monteiro@example.cv")

        c = {
            k: Collaborator.objects.create(name=n, department=d, role=r, extension=x, email=f"{k}@example.cv")
            for k, n, d, r, x in [
                ("marta", "Marta Silva", "Finance", "Accountant", "4012"),
                ("joao", "João Tavares", "Urban Planning", "Architect", "4031"),
                ("carla", "Carla Fortes", "Councillors' Office", "Secretary", "4017"),
                ("pedro", "Pedro Gomes", "Human Resources", "Technician", "4045"),
                ("lina", "Lina Santos", "Reception", "Receptionist", "4001"),
            ]
        }

        e = {
            k: Equipment.objects.create(asset_code=a, kind=kind, brand=b, model=m, serial=s, operating_system=os, location=loc)
            for k, a, kind, b, m, s, os, loc in [
                ("lap1", "CMS-0142", "laptop", "Toshiba", "Satellite Pro R50-C", "5G123456Q", "Windows 11 Pro", "Meeting room"),
                ("pc1", "CMS-0087", "desktop", "HP", "ProDesk 400 G7", "CZC1234XYZ", "Windows 10 Pro", "Finance, room 2"),
                ("prn1", "CMS-0203", "printer", "Kyocera", "TASKalfa 3253ci", "VCF1234567", "", "2nd floor corridor"),
                ("pc2", "CMS-0110", "desktop", "Dell", "OptiPlex 3080", "7HXQ123", "Windows 11 Pro", "Urban Planning"),
                ("mon1", "CMS-0155", "monitor", "Samsung", "S24R350", "ZZ12AB34", "", "Reception"),
            ]
        }

        def ticket(n, title, desc, cat, prio, req, eq, who, status, opened, closed=None, starred=False, obs=""):
            return Ticket.objects.create(
                number=n, title=title, description=desc, category=cat, priority=prio, requester=c[req],
                equipment=e.get(eq), assignee=who, status=status, opened_at=opened, closed_at=closed,
                starred=starred, observations=obs,
            )

        t1 = ticket(1, "Prepare laptop for Teams meeting", "Set up the laptop in the meeting room for a **Microsoft Teams** video call at 10:00.",
                    "other", "normal", "carla", "lap1", me, "solved", ago(27, 2), ago(27, 1))
        t2 = ticket(2, "Printer jams on every A3 job", "Large printer on the 2nd floor jams with A3 paper.\n\nMaintenance contract is with the supplier.",
                    "fault", "high", "joao", "prn1", rui, "replacement", ago(20), ago(18),
                    obs="Supplier confirmed the fuser unit is beyond repair.")
        t3 = ticket(3, "Reinstall Windows and office software", "PC is very slow and shows disk errors at boot.",
                    "maintenance", "normal", "marta", "pc1", me, "awaiting_part", ago(6), starred=True)
        t4 = ticket(4, "Cannot access shared folder", "Shared folder `\\\\files\\urbanismo` returns *Access denied*.",
                    "access", "high", "joao", "pc2", me, "pending", ago(2))
        ticket(5, "New e-mail account", "New staff member in HR needs an institutional e-mail account.",
               "email", "low", "pedro", None, None, "", ago(1))
        ticket(6, "Monitor flickering", "Reception monitor flickers after ~10 minutes.",
               "fault", "normal", "lina", "mon1", None, "", ago(0, 5))
        ticket(7, "VPN drops at night", "Remote connection drops every night around 22:00.",
               "network", "critical", "marta", None, rui, "partial", ago(3), starred=True)

        def log(t, who, text, days, hours=0, minutes=None, status=False):
            WorkLogEntry.objects.create(ticket=t, author=who, text=text, created_at=ago(days, hours), minutes=minutes, is_status_change=status)

        log(t1, me, "Connected the laptop to the projector and tested Teams audio and camera.", 27, 2, 20)
        log(t1, me, "Status → **Solved**", 27, 1, status=True)
        log(t2, rui, "Cleaned the paper path and replaced the pickup roller. Still jams.", 19, 0, 45)
        log(t2, rui, "Status → **Replacement necessary**", 18, status=True)
        log(t3, me, "Backed up the user's documents to the file server.", 6, 0, 30)
        log(t3, me, "SMART test: **reallocated sectors 412**. The disk is failing.", 5, 20, 15)
        log(t3, me, "Status → **Awaiting part / material**", 5, 19, status=True)
        log(t3, me, "Ordered a 512 GB SSD. Supplier says delivery on Monday.", 5, 18)
        log(t4, me, "Checked group membership: user is not in `GG_Urbanismo`.", 1, 20, 10)
        self.stdout.write(self.style.SUCCESS("Sample data created."))
