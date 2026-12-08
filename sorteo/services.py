import base64
import binascii
import re
import secrets

MAX_FOTO = 280_000  # caracteres (~200 KB). El front la reduce a ~50 KB.
PATRON_FOTO = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/]+={0,2})$")
ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_RNG = secrets.SystemRandom()


def generar_codigo_invitacion():
    """Genera un código secreto único tipo 'A7K9-M2P4' sin caracteres ambiguos."""
    parte1 = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(4))
    parte2 = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(4))
    return f"{parte1}-{parte2}"


def normalizar_codigo(valor):
    """Limpia espacios y guiones para comparar códigos sin fricción."""
    return re.sub(r"[\s-]+", "", str(valor or "")).upper()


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
        _RNG.shuffle(mezcla)
        if all(a != b for a, b in zip(ids, mezcla)):
            return dict(zip(ids, mezcla))
