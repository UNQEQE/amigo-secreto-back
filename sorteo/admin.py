from django.contrib import admin

from .models import Participante


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "user", "creado")
    search_fields = ("nombre",)
    exclude = ("foto",)  # es un texto enorme; se gestiona desde el panel del front


# Asignacion NO se registra en Django Admin a propósito para que nadie pueda
# ver quién le regala a quién desde /admin/.
