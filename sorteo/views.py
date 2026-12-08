import secrets

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Asignacion, Participante
from .permissions import EsAdmin
from .serializers import ParticipanteAdminSerializer, ParticipanteSerializer
from .services import (
    generar_asignaciones,
    generar_codigo_invitacion,
    limpiar_nombre,
    normalizar_codigo,
    validar_foto,
)

User = get_user_model()

MINIMO_PARTICIPANTES = 3
MINIMO_PASSWORD = 6
LARGO_MAXIMO_NOMBRE = 40


def sin_cache(response):
    """Evita que navegadores o proxies guarden resultados secretos en caché."""
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response["Pragma"] = "no-cache"
    return response


def error(detalle, codigo=status.HTTP_400_BAD_REQUEST):
    """Los errores siempre salen como {"detail": "mensaje"} (lo que espera el front)."""
    return Response({"detail": detalle}, status=codigo)


def hay_sorteo():
    return Asignacion.objects.exists()


def es_admin(user):
    return user.is_staff or user.is_superuser


def datos_usuario(user):
    participante = Participante.objects.filter(user=user).first()
    return {
        "id": user.id,
        "nombre": participante.nombre if participante else user.username,
        "es_admin": es_admin(user),
        "participante": ParticipanteSerializer(participante).data if participante else None,
    }


def respuesta_sesion(user, codigo=status.HTTP_200_OK):
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "usuario": datos_usuario(user)}, status=codigo)


def validar_nombre(valor):
    """Devuelve (nombre_limpio, mensaje_de_error)."""
    nombre = limpiar_nombre(valor)
    if not nombre:
        return nombre, "Escribe un nombre."
    if len(nombre) > LARGO_MAXIMO_NOMBRE:
        return nombre, f"El nombre no puede pasar de {LARGO_MAXIMO_NOMBRE} caracteres."
    return nombre, None


# ───────────────────────── Autenticación ─────────────────────────


class AuthBaseView(APIView):
    authentication_classes = []  # un token viejo no debe estorbar al entrar
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class RegistroView(AuthBaseView):
    """
    Crea la cuenta de alguien que YA está en la lista del administrador.
    Requiere nombre, el código secreto de invitación entregado por el admin y contraseña.
    """

    def post(self, request):
        nombre, problema = validar_nombre(request.data.get("nombre"))
        if problema:
            return error(problema)
        codigo = normalizar_codigo(request.data.get("codigo") or request.data.get("codigo_invitacion"))
        if not codigo:
            return error("Escribe el código de invitación que te dio el administrador.")
        password = str(request.data.get("password") or "")
        if len(password) < MINIMO_PASSWORD:
            return error(f"La contraseña debe tener al menos {MINIMO_PASSWORD} caracteres.")

        error_generico = "No pudimos verificar tus datos. Revisa tu nombre y código de invitación."

        with transaction.atomic():
            participante = Participante.objects.select_for_update().filter(nombre__iexact=nombre).first()
            codigo_real = normalizar_codigo(participante.codigo_invitacion) if participante else ""
            if (
                participante is None
                or participante.user_id is not None
                or not secrets.compare_digest(codigo_real, codigo)
            ):
                return error(error_generico)
            if User.objects.filter(username__iexact=participante.nombre).exists():
                return error(error_generico)
            user = User.objects.create_user(username=participante.nombre, password=password)
            participante.user = user
            # Rota el código para que el anterior quede invalidado incluso en la base de datos.
            participante.codigo_invitacion = generar_codigo_invitacion()
            participante.save(update_fields=["user", "codigo_invitacion"])

        return sin_cache(respuesta_sesion(user, status.HTTP_201_CREATED))


class LoginView(AuthBaseView):
    def post(self, request):
        nombre = limpiar_nombre(request.data.get("nombre"))
        password = str(request.data.get("password") or "")
        user = (
            User.objects.filter(username=nombre).first()
            or User.objects.filter(username__iexact=nombre).first()
        )
        if user is None or not user.is_active or not user.check_password(password):
            return error("Nombre o contraseña incorrectos.")
        return respuesta_sesion(user)


class LogoutView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegenerarCodigoView(APIView):
    """Genera un nuevo código de invitación si se filtró antes del registro (solo admin)."""

    permission_classes = [EsAdmin]

    def post(self, request, pk):
        participante = get_object_or_404(Participante, pk=pk)
        if participante.user_id is not None:
            return error("Esta persona ya creó su cuenta.", status.HTTP_409_CONFLICT)
        participante.codigo_invitacion = generar_codigo_invitacion()
        participante.save(update_fields=["codigo_invitacion"])
        return sin_cache(Response(ParticipanteAdminSerializer(participante).data))


class YoView(APIView):
    def get(self, request):
        return Response(datos_usuario(request.user))


# ───────────────────── Participantes (solo admin) ─────────────────────


class ParticipanteListView(APIView):
    permission_classes = [EsAdmin]

    def get(self, request):
        participantes = Participante.objects.all()
        return sin_cache(Response(ParticipanteAdminSerializer(participantes, many=True).data))

    def post(self, request):
        if hay_sorteo():
            return error("El sorteo ya se realizó. Reinícialo para agregar gente.", status.HTTP_409_CONFLICT)

        nombre, problema = validar_nombre(request.data.get("nombre"))
        if problema:
            return error(problema)
        try:
            foto = validar_foto(request.data.get("foto"))
        except ValueError as e:
            return error(str(e))
        if Participante.objects.filter(nombre__iexact=nombre).exists():
            return error(f'"{nombre}" ya está en la lista.')

        # El administrador puede anotarse a sí mismo: "soy_yo" o escribiendo su mismo usuario.
        vincular = request.data.get("soy_yo") is True or nombre.lower() == request.user.username.lower()
        if vincular:
            if Participante.objects.filter(user=request.user).exists():
                return error("Tu cuenta ya está en la lista de participantes.")
        elif User.objects.filter(username__iexact=nombre).exists():
            return error(f'Ya existe una cuenta llamada "{nombre}". Usa otro nombre.')

        try:
            participante = Participante.objects.create(
                nombre=nombre, foto=foto, user=request.user if vincular else None
            )
        except IntegrityError:
            return error(f'"{nombre}" ya está en la lista.')
        return sin_cache(Response(ParticipanteAdminSerializer(participante).data, status=status.HTTP_201_CREATED))


class ParticipanteDetailView(APIView):
    permission_classes = [EsAdmin]

    def patch(self, request, pk):
        """Cambia el nombre y/o la foto (la foto se puede cambiar incluso después del sorteo)."""
        participante = get_object_or_404(Participante, pk=pk)
        usuario = participante.user
        cuenta_admin = usuario is not None and es_admin(usuario)

        with transaction.atomic():
            if "nombre" in request.data:
                nombre, problema = validar_nombre(request.data.get("nombre"))
                if problema:
                    return error(problema)
                if Participante.objects.filter(nombre__iexact=nombre).exclude(pk=pk).exists():
                    return error(f'"{nombre}" ya está en la lista.')
                if not cuenta_admin:
                    otras = User.objects.filter(username__iexact=nombre)
                    if usuario is not None:
                        otras = otras.exclude(pk=usuario.pk)
                    if otras.exists():
                        return error(f'Ya existe una cuenta llamada "{nombre}". Usa otro nombre.')
                    if usuario is not None:
                        usuario.username = nombre
                        usuario.save(update_fields=["username"])
                participante.nombre = nombre

            if "foto" in request.data:
                try:
                    participante.foto = validar_foto(request.data.get("foto"))
                except ValueError as e:
                    return error(str(e))

            participante.save()
        return Response(ParticipanteAdminSerializer(participante).data)

    def delete(self, request, pk):
        participante = get_object_or_404(Participante, pk=pk)
        if hay_sorteo():
            return error("El sorteo ya se realizó. Reinícialo para quitar gente.", status.HTTP_409_CONFLICT)
        usuario = participante.user
        with transaction.atomic():
            participante.delete()
            if usuario is not None and not es_admin(usuario):
                usuario.delete()  # su cuenta deja de tener sentido
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegenerarCodigoView(APIView):
    """Genera un nuevo código de invitación si se filtró antes del registro (solo admin)."""

    permission_classes = [EsAdmin]

    def post(self, request, pk):
        participante = get_object_or_404(Participante, pk=pk)
        if participante.user_id is not None:
            return error("Esta persona ya creó su cuenta.", status.HTTP_409_CONFLICT)
        participante.codigo_invitacion = generar_codigo_invitacion()
        participante.save(update_fields=["codigo_invitacion"])
        return sin_cache(Response(ParticipanteAdminSerializer(participante).data))


# ───────────────────────── Sorteo ─────────────────────────


class EstadoSorteoView(APIView):
    def get(self, request):
        return Response({"sorteado": hay_sorteo()})


class SorteoView(APIView):
    """Realiza el sorteo automático (solo admin)."""

    permission_classes = [EsAdmin]

    def post(self, request):
        if hay_sorteo():
            return error("El sorteo ya se realizó.", status.HTTP_409_CONFLICT)

        ids = list(Participante.objects.order_by("id").values_list("id", flat=True))
        if len(ids) < MINIMO_PARTICIPANTES:
            return error(f"Se necesitan al menos {MINIMO_PARTICIPANTES} participantes.")

        asignaciones = generar_asignaciones(ids)
        with transaction.atomic():
            Asignacion.objects.bulk_create(
                [Asignacion(quien_regala_id=a, recibe_id=b) for a, b in asignaciones.items()]
            )
        return Response({"sorteado": True}, status=status.HTTP_201_CREATED)


class ReiniciarSorteoView(APIView):
    permission_classes = [EsAdmin]

    def post(self, request):
        Asignacion.objects.all().delete()
        return Response({"sorteado": False})


class MiAmigoView(APIView):
    """Cada persona solo puede ver SU propio amigo secreto."""

    def get(self, request):
        sorteado = hay_sorteo()
        participante = Participante.objects.filter(user=request.user).first()
        if participante is None:
            return sin_cache(Response({"participa": False, "sorteado": sorteado, "amigo": None}))

        asignacion = (
            Asignacion.objects.select_related("recibe").filter(quien_regala=participante).first()
        )
        amigo = ParticipanteSerializer(asignacion.recibe).data if asignacion else None
        return sin_cache(Response({"participa": True, "sorteado": sorteado, "amigo": amigo}))
