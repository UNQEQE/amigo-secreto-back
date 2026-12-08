from django.contrib import admin

from .models import Asignacion, Participante


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "user", "creado")
    search_fields = ("nombre",)
    exclude = ("foto",)  # es un texto enorme; se gestiona desde el panel del front


@admin.register(Asignacion)
class AsignacionAdmin(admin.ModelAdmin):
    list_display = ("quien_regala", "recibe")
