from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

from .services import generar_codigo_invitacion


class Participante(models.Model):
    nombre = models.CharField(max_length=40)
    # Foto ya reducida por el front, guardada como "data:image/jpeg;base64,..."
    foto = models.TextField(blank=True, default="")
    # Cuenta con la que la persona inicia sesión (queda vacía hasta que se registra)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="participante",
    )
    # Código secreto único que el admin entrega en privado para poder crear la cuenta
    codigo_invitacion = models.CharField(
        max_length=16,
        unique=True,
        default=generar_codigo_invitacion,
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            # No se permiten nombres repetidos (sin distinguir mayúsculas)
            models.UniqueConstraint(Lower("nombre"), name="participante_nombre_unico"),
        ]

    def __str__(self):
        return self.nombre


class Asignacion(models.Model):
    """Quién le regala a quién. Cada persona regala una vez y recibe una vez."""

    quien_regala = models.OneToOneField(
        Participante, on_delete=models.CASCADE, related_name="asignacion_como_regalador"
    )
    recibe = models.OneToOneField(
        Participante, on_delete=models.CASCADE, related_name="asignacion_como_receptor"
    )

    class Meta:
        verbose_name = "asignación"
        verbose_name_plural = "asignaciones"

    def __str__(self):
        return f"{self.quien_regala} → {self.recibe}"
