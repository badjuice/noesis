"""Past result changes in the work log learn what the result was before, from the entry before them.

The first change of a ticket counts as "from none" only when it was logged as the ticket was created
(the form sets the first result then); otherwise what came before isn't known and the entry stays as it was.
"""
from datetime import timedelta

from django.db import migrations


def fill_previous(apps, schema_editor):
    Ticket = apps.get_model("tickets", "Ticket")
    WorkLogEntry = apps.get_model("tickets", "WorkLogEntry")
    for t in Ticket.objects.all().only("pk", "created_at"):
        before = None
        for e in WorkLogEntry.objects.filter(ticket_id=t.pk, event="status").order_by("created_at", "id"):
            data = dict(e.event_data or {})
            if "previous" not in data:
                if before is not None:
                    data["previous"] = before
                elif t.created_at and abs(e.created_at - t.created_at) < timedelta(minutes=1):
                    data["previous"] = ""
                if "previous" in data:
                    e.event_data = data
                    e.save(update_fields=["event_data"])
            before = data.get("status") or ""


class Migration(migrations.Migration):
    dependencies = [("tickets", "0005_link_solves")]
    operations = [migrations.RunPython(fill_previous, migrations.RunPython.noop)]
