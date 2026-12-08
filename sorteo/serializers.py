from rest_framework import serializers

from .models import Participante


class ParticipanteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Participante
        fields = ["id", "nombre", "foto"]


class ParticipanteAdminSerializer(serializers.ModelSerializer):
    registrado = serializers.SerializerMethodField()

    class Meta:
        model = Participante
        fields = ["id", "nombre", "foto", "registrado"]

    def get_registrado(self, obj):
        return obj.user_id is not None
