from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("sorteo", "0003_participante_codigo_invitacion"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="participante",
            name="codigo_invitacion",
        ),
    ]
