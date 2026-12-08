from rest_framework import serializers

from .models import Participante


class ParticipanteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Participante
        fields = ["id", "nombre", "foto"]


class ParticipanteAdminSerializer(serializers.ModelSerializer):
    registrado = serializers.SerializerMethodField()
    codigo_invitacion = serializers.SerializerMethodField()

    class Meta:
        model = Participante
        fields = ["id", "nombre", "foto", "registrado", "codigo_invitacion"]

    def get_registrado(self, obj):
        return obj.user_id is not None

    def get_codigo_invitacion(self, obj):
        # Una vez creada la cuenta, el código deja de exponerse y ya no sirve.
        return None if obj.user_id is not None else obj.codigo_invitacion
