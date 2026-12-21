"""Work log events become structured (what happened + its details), so they read as sentences in the
language of whoever looks. Entries written before this are recognised from their text, in English or
Portuguese; anything else stays as written."""
import re

from django.db import migrations, models
from django.utils import translation

PATTERNS = [
    ("status", re.compile(r"^(?:Result|Resultado) → \*\*(?P<label>.+)\*\*$")),
    ("assigned", re.compile(r"^(?:Technician|Técnico) → \*\*(?P<name>.+)\*\*$")),
    ("unassigned", re.compile(r"^(?:Technician removed \(was|Técnico removido \(era) (?P<name>.+)\)$")),
    ("signed_form", re.compile(r"^(?:Signed form attached|Ficha assinada anexada)\.?$")),
]


def status_by_label():
    from tickets.models import STATUSES

    labels = {}
    for lang in ("en", "pt"):
        with translation.override(lang):
            labels.update({str(label): key for key, label in STATUSES})
    return labels


def forwards(apps, schema_editor):
    Entry = apps.get_model("tickets", "WorkLogEntry")
    labels = status_by_label()
    for e in Entry.objects.filter(is_event=True, event=""):
        for event, pattern in PATTERNS:
            m = pattern.match(e.text.strip())
            if not m:
                continue
            data = {}
            if event == "status":
                if m.group("label") not in labels:
                    break
                data = {"status": labels[m.group("label")]}
            elif event in ("assigned", "unassigned"):
                data = {"name": m.group("name")}
            e.event, e.event_data = event, data
            e.save(update_fields=["event", "event_data"])
            break


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0002_conclusion_date"),
    ]

    operations = [
        migrations.AddField(model_name="worklogentry", name="event", field=models.CharField(blank=True, max_length=20)),
        migrations.AddField(model_name="worklogentry", name="event_data", field=models.JSONField(blank=True, default=dict)),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
