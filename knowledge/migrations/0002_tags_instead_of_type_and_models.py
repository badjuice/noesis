"""Articles no longer have a type of request or equipment models: what they held becomes tags."""
from django.conf import settings
from django.db import migrations

# The labels as the app showed them, in its default language (tags are text the person reads).
LABELS = {
    "pt": {"fault": "Avaria", "software": "Software", "network": "Rede / Internet", "printing": "Impressão",
           "email": "E-mail", "system": "Sistema / Aplicação", "install": "Instalação / Configuração",
           "maintenance": "Manutenção", "security": "Segurança", "access": "Acesso"},
    "en": {"fault": "Fault", "software": "Software", "network": "Network / Internet", "printing": "Printing",
           "email": "E-mail", "system": "System / Application", "install": "Installation / Configuration",
           "maintenance": "Maintenance", "security": "Security", "access": "Access"},
}


def forwards(apps, schema_editor):
    Article = apps.get_model("knowledge", "Article")
    Tag = apps.get_model("knowledge", "Tag")
    labels = LABELS["pt" if str(settings.LANGUAGE_CODE).startswith("pt") else "en"]
    tags = {t.name.casefold(): t for t in Tag.objects.all()}

    def tag(name):
        name = " ".join(name.split())[:40]
        if name.casefold() not in tags:
            tags[name.casefold()] = Tag.objects.create(name=name)
        return tags[name.casefold()]

    for a in Article.objects.all():
        names = [labels[a.category]] if a.category in labels else []
        names += [m for m in a.applies_to.split(",") if m.strip()]
        if names:
            a.tags.add(*{tag(n).pk: tag(n) for n in names}.values())


class Migration(migrations.Migration):
    dependencies = [("knowledge", "0001_initial")]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
        migrations.RemoveField(model_name="article", name="applies_to"),
        migrations.RemoveField(model_name="article", name="category"),
    ]
