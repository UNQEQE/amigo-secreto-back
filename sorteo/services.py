import base64
import binascii
import random
import re

MAX_FOTO = 280_000  # caracteres (~200 KB). El front la reduce a ~50 KB.
PATRON_FOTO = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/]+={0,2})$")


def limpiar_nombre(valor):
    """Quita espacios sobrantes: '  Ana   María ' -> 'Ana María'."""
    return " ".join(str(valor or "").split())


def validar_foto(valor):
    """Devuelve la foto validada ('' si no hay) o lanza ValueError con un mensaje."""
    if valor in (None, ""):
        return ""
    if not isinstance(valor, str) or len(valor) > MAX_FOTO:
        raise ValueError("La foto es muy pesada. Usa una imagen más pequeña.")
    coincide = PATRON_FOTO.match(valor)
    if not coincide:
        raise ValueError("La foto debe ser una imagen JPG, PNG o WEBP.")
    try:
        base64.b64decode(coincide.group(2), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("La imagen está dañada.")
    return valor


def generar_asignaciones(ids):
    """
    Devuelve {id_que_regala: id_que_recibe} sin que nadie se regale a sí mismo.
    Mezcla la lista hasta que ninguna posición coincida (en promedio ~3 intentos).
    """
    if len(ids) < 2:
        raise ValueError("Se necesitan al menos 2 participantes.")
    while True:
        mezcla = ids[:]
        random.shuffle(mezcla)
        if all(a != b for a, b in zip(ids, mezcla)):
            return dict(zip(ids, mezcla))
