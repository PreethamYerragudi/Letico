from django.db import migrations


def seed_sports(apps, schema_editor):
    Sport = apps.get_model("letico", "Sport")
    for name in ("Football", "Basketball", "Tennis", "Cricket", "Volleyball", "Running"):
        Sport.objects.using(schema_editor.connection.alias).get_or_create(sport_name=name)


class Migration(migrations.Migration):
    dependencies = [("letico", "0001_initial")]
    operations = [migrations.RunPython(seed_sports, migrations.RunPython.noop)]
