from django.contrib import admin

from .models import Participante


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "user", "creado")
    search_fields = ("nombre",)
    exclude = ("foto", "codigo_invitacion")  # datos sensibles/pesados; se gestionan en el front


# Asignacion NO se registra en Django Admin a propósito para que nadie pueda
# ver quién le regala a quién desde /admin/.
