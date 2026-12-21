"""Import a backup: python manage.py noesis_import file.zip --user name [--section knowledge ...] [--dry-run]"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from transfer.backup import SECTIONS, BackupError, import_backup


class Command(BaseCommand):
    help = "Import a Noesis ZIP backup. Adds what is new; records already in Noesis are left as they are."

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--user", required=True, help="The account doing the import (owner of imported reminders).")
        parser.add_argument("--section", action="append", choices=SECTIONS, help="Only these; repeat for several.")
        parser.add_argument("--dry-run", action="store_true", help="Only say what would be added.")

    def handle(self, *args, **opts):
        user = get_user_model().objects.filter(username=opts["user"]).first()
        if user is None:
            raise CommandError(f"No account named {opts['user']}.")
        try:
            with open(opts["file"], "rb") as fh:
                report, _manifest = import_backup(fh, user, opts["section"], opts["dry_run"])
        except (OSError, BackupError) as e:
            raise CommandError(str(e)) from e
        verb = "Would add" if opts["dry_run"] else "Added"
        for name, s in report.sections.items():
            self.stdout.write(f"{name}: {verb.lower()} {s['added']}, already there {len(s['skipped'])}")
        self.stdout.write(f"{verb} {report.total_added} records and {report.files} files.")
        if report.unknown_people:
            self.stdout.write("Accounts not found (left blank): " + ", ".join(sorted(report.unknown_people)))
