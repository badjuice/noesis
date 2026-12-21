"""The intervention date becomes the conclusion date, typed with the conclusion time.
The start time goes: the opening date and time say when the work began."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(model_name="ticket", old_name="intervention_date", new_name="end_date"),
        migrations.AlterField(model_name="ticket", name="end_date",
                              field=models.DateField(blank=True, null=True, verbose_name="conclusion date")),
        migrations.AlterField(model_name="ticket", name="end_time",
                              field=models.TimeField(blank=True, null=True, verbose_name="conclusion time")),
        migrations.RemoveField(model_name="ticket", name="start_time"),
    ]
