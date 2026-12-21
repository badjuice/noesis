"""Write a backup: python manage.py noesis_export [--section tickets ...] [--user name] [--out file.zip]"""
import shutil

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from transfer.backup import SECTIONS, export_backup


class Command(BaseCommand):
    help = "Export Noesis data to a ZIP backup (every kind of data unless --section is given)."

    def add_arguments(self, parser):
        parser.add_argument("--section", action="append", choices=SECTIONS, help="Repeat for several.")
        parser.add_argument("--user", help="Whose reminders to include (reminders are skipped without it).")
        parser.add_argument("--out", help="Where to write it (default: noesis-YYYY-MM-DD.zip here).")

    def handle(self, *args, **opts):
        user = None
        if opts["user"]:
            user = get_user_model().objects.filter(username=opts["user"]).first()
            if user is None:
                raise CommandError(f"No account named {opts['user']}.")
        path = opts["out"] or f"noesis-{timezone.localdate():%Y-%m-%d}.zip"
        with export_backup(opts["section"] or SECTIONS, user) as tmp, open(path, "wb") as out:
            shutil.copyfileobj(tmp, out)
        self.stdout.write(f"Backup written to {path}")
