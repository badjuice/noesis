"""Fill an EMPTY development database with fictional demo data.

Only runs with NOESIS_DEBUG=1, and only if there are no tickets yet. Use a separate data folder for it:

    NOESIS_DEBUG=1 NOESIS_DATA_DIR=.devdata python manage.py migrate
    NOESIS_DEBUG=1 NOESIS_DATA_DIR=.devdata python manage.py seed_demo

Demo login: user "demo", password "demo-noesis-2026" (development only).
Use your own login instead with --username, --email and --password.
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts.models import User
from contacts.models import Collaborator
from inventory.models import Equipment
from tickets.models import Ticket, WorkLogEntry

DEMO_USER, DEMO_PASSWORD = "demo", "demo-noesis-2026"


class Command(BaseCommand):
    help = "Create fictional demo data in an empty development database."

    def add_arguments(self, parser):
        parser.add_argument("--username", default=DEMO_USER)
        parser.add_argument("--email", default="ana.lopes@example.cv")
        parser.add_argument("--password", default=DEMO_PASSWORD)

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with NOESIS_DEBUG=1.")
        if Ticket.objects.exists():
            raise CommandError("The database already has tickets; seed_demo only fills an empty one.")

        now = timezone.now()
        ago = lambda d, h=0: now - timedelta(days=d, hours=h)  # noqa: E731

        own = options["username"] != DEMO_USER
        me, created = User.objects.get_or_create(username=options["username"], defaults={
            "display_name": "" if own else "Ana Lopes", "email": options["email"], "is_staff": True, "is_superuser": True})
        if created:
            me.set_password(options["password"])
            me.save()
        rui = User.objects.create(username="rui", display_name="Rui Monteiro", email="rui.monteiro@example.cv")
        rui.set_unusable_password()
        rui.save()

        people = {}
        for key, name, dept, role, ext, email in [
            ("marta", "Marta Silva", "Finanças", "Contabilista", "4012", "marta.silva@example.cv"),
            ("joao", "João Tavares", "Urbanismo", "Arquiteto", "4031", "joao.tavares@example.cv"),
            ("carla", "Carla Fortes", "Gabinete dos Vereadores", "Secretária", "4017", "carla.fortes@example.cv"),
            ("pedro", "Pedro Gomes", "Recursos Humanos", "Técnico", "4045", ""),
            ("lina", "Lina Santos", "Receção", "Rececionista", "4001", "lina.santos@example.cv"),
        ]:
            c = Collaborator.objects.create(name=name, department=dept, role=role)
            c.phones.create(kind="extension", number=ext, primary=True)
            if email:
                c.emails.create(kind="institutional", address=email, primary=True)
            people[key] = c
        people["marta"].phones.create(kind="mobile", number="+238 900 00 00")
        people["marta"].emails.create(kind="personal", address="marta.personal@example.com")

        eq = {}
        for key, asset, kind, brand, model, serial, os_, loc, user in [
            ("lap1", "CMS-0142", "laptop", "Toshiba", "Satellite Pro R50-C", "5G123456Q", "Windows 11 Pro", "Sala de reunião", "carla"),
            ("pc1", "CMS-0087", "desktop", "HP", "ProDesk 400 G7", "CZC1234XYZ", "Windows 10 Pro", "Finanças, sala 2", "marta"),
            ("prn1", "CMS-0203", "printer", "Kyocera", "TASKalfa 3253ci", "VCF1234567", "", "Corredor 2.º piso", None),
            ("pc2", "CMS-0110", "desktop", "Dell", "OptiPlex 3080", "7HXQ123", "Windows 11 Pro", "Urbanismo", "joao"),
            ("mon1", "CMS-0155", "monitor", "Samsung", "S24R350", "ZZ12AB34", "", "Receção", "lina"),
        ]:
            eq[key] = Equipment.objects.create(asset_code=asset, kind=kind, brand=brand, model=model, serial=serial,
                                               operating_system=os_, location=loc, assigned_to=people.get(user))
        eq["prn1"].links.create(label="Manual (supplier site)", url="https://www.example.com/manuals/taskalfa-3253ci")

        def ticket(n, title, desc, cat, prio, req, e, who, status, opened, closed=None):
            t = Ticket(number=n, title=title, description=desc, category=cat, priority=prio, assignee=who,
                       opened_at=opened, end_date=opened.date(), created_by=me)
            t.copy_requester(people[req])
            if e:
                t.copy_equipment(eq[e])
            t.status, t.closed_at = status, closed
            if closed:
                t.closed_by = who
            t.save()
            return t

        t1 = ticket(1, "Preparar portátil para reunião Teams", "Preparação do computador para **webencontro** na sala de reunião, através do Microsoft Teams, às 10h00.",
                    "other", "normal", "carla", "lap1", me, "solved", ago(27, 2), ago(27, 1))
        t2 = ticket(2, "Impressora encrava em A3", "A impressora do 2.º piso encrava com papel A3.\n\nO contrato de manutenção é com o fornecedor.",
                    "fault", "high", "joao", "prn1", rui, "replacement", ago(20), ago(18))
        t3 = ticket(3, "Reinstalar Windows e programas", "PC muito lento, erros de disco no arranque.",
                    "maintenance", "normal", "marta", "pc1", me, "awaiting_part", ago(6))
        t4 = ticket(4, "Sem acesso à pasta partilhada", "A pasta `\\\\ficheiros\\urbanismo` dá *Acesso negado*.",
                    "access", "high", "joao", "pc2", me, "pending", ago(2))
        ticket(5, "Nova conta de e-mail", "Novo funcionário nos RH precisa de conta de e-mail institucional.",
               "email", "low", "pedro", None, None, "", ago(1))
        ticket(6, "Monitor a piscar", "O monitor da receção pisca após ~10 minutos.", "fault", "normal", "lina", "mon1", None, "", ago(0, 5))
        t3.starred_by.add(me)

        def log(t, who, text, d, h=0, minutes=None, event=False):
            if event:  # text is the new result
                e = WorkLogEntry.log_event(t, who, "status", status=text)
                e.created_at = ago(d, h)
                e.save(update_fields=["created_at"])
                return
            WorkLogEntry.objects.create(ticket=t, author=who, text=text, created_at=ago(d, h), minutes=minutes)

        log(t1, me, "Ligado o portátil ao projetor; testados áudio e câmara no Teams.", 27, 2, 20)
        log(t1, me, "solved", 27, 1, event=True)
        log(t2, rui, "Limpo o percurso do papel e substituído o rolo de alimentação. Continua a encravar.", 19, 0, 45)
        log(t2, rui, "replacement", 18, event=True)
        log(t3, me, "Cópia de segurança dos documentos do utilizador para o servidor.", 6, 0, 30)
        log(t3, me, "Teste SMART: **412 setores realocados**. O disco está a falhar.", 5, 20, 15)
        log(t3, me, "awaiting_part", 5, 19, event=True)
        log(t3, me, "Encomendado SSD de 512 GB. Entrega prevista para segunda-feira.", 5, 18)
        log(t4, me, "Verificados os grupos: o utilizador não está em `GG_Urbanismo`.", 1, 20, 10)
        self.stdout.write(self.style.SUCCESS(f"Demo data created. Log in as '{me.username}'."))
