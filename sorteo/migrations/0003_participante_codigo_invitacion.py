import secrets
from django.db import migrations, models

import sorteo.services


def poblar_codigos(apps, schema_editor):
    Participante = apps.get_model("sorteo", "Participante")
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    usados = set(
        Participante.objects.exclude(codigo_invitacion__isnull=True)
        .exclude(codigo_invitacion="")
        .values_list("codigo_invitacion", flat=True)
    )
    for p in Participante.objects.all():
        if p.codigo_invitacion:
            continue
        while True:
            codigo = (
                "".join(secrets.choice(alfabeto) for _ in range(4))
                + "-"
                + "".join(secrets.choice(alfabeto) for _ in range(4))
            )
            if codigo not in usados:
                usados.add(codigo)
                break
        p.codigo_invitacion = codigo
        p.save(update_fields=["codigo_invitacion"])


class Migration(migrations.Migration):

    dependencies = [
        ("sorteo", "0002_participante_foto_participante_user"),
    ]

    operations = [
        migrations.AddField(
            model_name="participante",
            name="codigo_invitacion",
            field=models.CharField(max_length=16, null=True),
        ),
        migrations.RunPython(poblar_codigos, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="participante",
            name="codigo_invitacion",
            field=models.CharField(
                default=sorteo.services.generar_codigo_invitacion,
                max_length=16,
                unique=True,
            ),
        ),
    ]
