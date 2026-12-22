from django.db import migrations


def direct_lines_to_extensions(apps, schema_editor):
    """Numbers saved as direct lines (333 4099) become the extension (4099): the prefix is implied.

    A person who then has the same extension twice keeps one (the primary one, if either is).
    """
    from common import phones

    Phone = apps.get_model("contacts", "Phone")
    for p in Phone.objects.all():
        ext = phones.extension(p.number)
        if ext:
            p.number, p.kind = ext, "extension"
            p.save(update_fields=["number", "kind"])
    seen = set()
    for p in Phone.objects.order_by("collaborator_id", "-primary", "id"):
        key = (p.collaborator_id, p.number)
        if key in seen:
            p.delete()
        else:
            seen.add(key)


class Migration(migrations.Migration):
    dependencies = [("contacts", "0001_initial")]
    operations = [migrations.RunPython(direct_lines_to_extensions, migrations.RunPython.noop)]
