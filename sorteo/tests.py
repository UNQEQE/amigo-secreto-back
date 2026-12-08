from django.contrib import admin as django_admin
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Asignacion, Participante
from .services import generar_asignaciones

User = get_user_model()
FOTO = "data:image/png;base64,iVBORw0KGgo="


class SorteoServiceTests(TestCase):
    def test_nadie_se_regala_a_si_mismo_y_todos_reciben_uno(self):
        for _ in range(200):
            ids = list(range(1, 8))
            res = generar_asignaciones(ids)
            self.assertTrue(all(k != v for k, v in res.items()))
            self.assertEqual(sorted(res.values()), ids)


class BaseApiTest(TestCase):
    def setUp(self):
        cache.clear()  # reinicia el límite de intentos entre pruebas
        User.objects.create_superuser("admin", password="admin1234")
        self.anon = APIClient()
        self.admin = self.entrar("admin", "admin1234")

    def entrar(self, nombre, password):
        c = APIClient()
        r = c.post("/api/auth/login/", {"nombre": nombre, "password": password}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        c.credentials(HTTP_AUTHORIZATION=f"Token {r.json()['token']}")
        return c

    def agregar(self, *nombres):
        for n in nombres:
            r = self.admin.post("/api/participantes/", {"nombre": n, "foto": FOTO}, format="json")
            self.assertEqual(r.status_code, 201, r.content)

    def registrar(self, nombre, password="clave_segura", codigo=None):
        if codigo is None:
            p = Participante.objects.get(nombre__iexact=nombre)
            codigo = p.codigo_invitacion
        c = APIClient()
        r = c.post(
            "/api/auth/registro/",
            {"nombre": nombre, "codigo": codigo, "password": password},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.content)
        c.credentials(HTTP_AUTHORIZATION=f"Token {r.json()['token']}")
        return c


class AuthTests(BaseApiTest):
    def test_registro_solo_si_esta_en_la_lista_y_con_codigo_valido(self):
        self.agregar("Ana")
        r_inexistente = self.anon.post(
            "/api/auth/registro/",
            {"nombre": "Nadie", "codigo": "AAAA-BBBB", "password": "clave_segura"},
            format="json",
        )
        r_codigo_malo = self.anon.post(
            "/api/auth/registro/",
            {"nombre": "Ana", "codigo": "AAAA-BBBB", "password": "clave_segura"},
            format="json",
        )
        self.assertEqual(r_inexistente.status_code, 400)
        self.assertEqual(r_codigo_malo.status_code, 400)
        # Mismo error genérico para impedir adivinar quién está en la lista
        self.assertEqual(r_inexistente.json()["detail"], r_codigo_malo.json()["detail"])

    def test_registro_sin_codigo_falla(self):
        self.agregar("Ana")
        r = self.anon.post(
            "/api/auth/registro/",
            {"nombre": "Ana", "password": "clave_segura"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_registro_login_y_yo(self):
        self.agregar("Ana")
        codigo = Participante.objects.get(nombre="Ana").codigo_invitacion
        # Acepta el código en minúsculas y sin guion
        c = self.registrar("ana", codigo=codigo.replace("-", "").lower())
        yo = c.get("/api/auth/yo/").json()
        self.assertEqual(yo["nombre"], "Ana")
        self.assertFalse(yo["es_admin"])
        self.assertEqual(yo["participante"]["nombre"], "Ana")
        self.assertNotIn("codigo_invitacion", yo["participante"])
        self.entrar("ANA", "clave_segura")
        r = self.anon.post("/api/auth/login/", {"nombre": "Ana", "password": "mala"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_registro_duplicado_y_clave_corta(self):
        self.agregar("Ana", "Luis")
        codigo_ana = Participante.objects.get(nombre="Ana").codigo_invitacion
        codigo_luis = Participante.objects.get(nombre="Luis").codigo_invitacion
        self.registrar("Ana")
        r = self.anon.post(
            "/api/auth/registro/",
            {"nombre": "Ana", "codigo": codigo_ana, "password": "otra_clave"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)
        r = self.anon.post(
            "/api/auth/registro/",
            {"nombre": "Luis", "codigo": codigo_luis, "password": "12345"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_admin_se_identifica(self):
        self.assertTrue(self.admin.get("/api/auth/yo/").json()["es_admin"])

    def test_sin_token_o_tras_logout(self):
        self.assertEqual(self.anon.get("/api/mi-amigo/").status_code, 401)
        self.agregar("Ana")
        c = self.registrar("Ana")
        self.assertEqual(c.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(c.get("/api/auth/yo/").status_code, 401)

    def test_throttle_bloquea_fuerza_bruta(self):
        self.agregar("Ana")
        cache.clear()  # descarta el login del admin hecho en setUp
        for _ in range(10):
            r = self.anon.post(
                "/api/auth/registro/",
                {"nombre": "Ana", "codigo": "XXXX-YYYY", "password": "clave_segura"},
                format="json",
            )
            self.assertEqual(r.status_code, 400)
        r_bloqueado = self.anon.post(
            "/api/auth/registro/",
            {"nombre": "Ana", "codigo": "XXXX-YYYY", "password": "clave_segura"},
            format="json",
        )
        self.assertEqual(r_bloqueado.status_code, 429)


class PermisosTests(BaseApiTest):
    def test_usuario_normal_no_puede_administrar(self):
        self.agregar("Ana", "Luis", "Marta")
        c = self.registrar("Ana")
        self.assertEqual(c.get("/api/participantes/").status_code, 403)
        self.assertEqual(c.post("/api/participantes/", {"nombre": "X"}, format="json").status_code, 403)
        self.assertEqual(c.post("/api/sorteo/").status_code, 403)
        self.assertEqual(c.post("/api/sorteo/reiniciar/").status_code, 403)
        p = Participante.objects.first()
        self.assertEqual(c.delete(f"/api/participantes/{p.id}/").status_code, 403)

    def test_sin_sesion_no_puede_administrar(self):
        self.assertEqual(self.anon.get("/api/participantes/").status_code, 401)


class ParticipantesTests(BaseApiTest):
    def test_agregar_listar_con_foto(self):
        self.agregar("Ana", "Luis")
        lista = self.admin.get("/api/participantes/").json()
        self.assertEqual([p["nombre"] for p in lista], ["Ana", "Luis"])
        self.assertEqual(lista[0]["foto"], FOTO)
        self.assertFalse(lista[0]["registrado"])

    def test_nombre_duplicado_y_vacio(self):
        self.agregar("Ana")
        r = self.admin.post("/api/participantes/", {"nombre": " ana "}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.admin.post("/api/participantes/", {"nombre": "  "}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_foto_invalida(self):
        for foto in ["hola", "data:text/html;base64,AAAA", "data:image/png;base64,%%%", "data:image/png;base64," + "A" * 300_000]:
            r = self.admin.post("/api/participantes/", {"nombre": "Zoe", "foto": foto}, format="json")
            self.assertEqual(r.status_code, 400, foto[:30])

    def test_sin_foto_es_valido(self):
        r = self.admin.post("/api/participantes/", {"nombre": "Zoe"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_eliminar_borra_la_cuenta_pero_no_la_del_admin(self):
        self.agregar("Ana")
        self.registrar("Ana")
        p = Participante.objects.get(nombre="Ana")
        self.assertEqual(self.admin.delete(f"/api/participantes/{p.id}/").status_code, 204)
        self.assertFalse(User.objects.filter(username="Ana").exists())
        self.assertTrue(User.objects.filter(username="admin").exists())
        self.assertEqual(self.admin.delete(f"/api/participantes/{p.id}/").status_code, 404)

    def test_editar_nombre_y_foto(self):
        self.agregar("Ana")
        c = self.registrar("Ana")
        p = Participante.objects.get(nombre="Ana")
        r = self.admin.patch(f"/api/participantes/{p.id}/", {"nombre": "Anita", "foto": ""}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["nombre"], "Anita")
        self.assertEqual(r.json()["foto"], "")
        self.assertTrue(User.objects.filter(username="Anita").exists())
        self.entrar("anita", "clave_segura")
        self.assertEqual(c.get("/api/auth/yo/").json()["nombre"], "Anita")

    def test_admin_se_anota_a_si_mismo_una_sola_vez(self):
        r = self.admin.post("/api/participantes/", {"nombre": "Eliansito", "soy_yo": True}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.admin.get("/api/auth/yo/").json()["participante"]["nombre"], "Eliansito")
        r = self.admin.post("/api/participantes/", {"nombre": "Otro", "soy_yo": True}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_admin_se_anota_con_su_mismo_usuario(self):
        r = self.admin.post("/api/participantes/", {"nombre": "Admin"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertIsNotNone(self.admin.get("/api/auth/yo/").json()["participante"])


class SorteoTests(BaseApiTest):
    def test_requiere_minimo_tres(self):
        self.agregar("Ana", "Luis")
        self.assertEqual(self.admin.post("/api/sorteo/").status_code, 400)
        self.assertEqual(self.admin.get("/api/sorteo/estado/").json(), {"sorteado": False})

    def test_mi_amigo_antes_del_sorteo(self):
        self.agregar("Ana")
        c = self.registrar("Ana")
        self.assertEqual(c.get("/api/mi-amigo/").json(), {"participa": True, "sorteado": False, "amigo": None})

    def test_flujo_completo_con_fotos(self):
        nombres = ["Ana", "Luis", "Marta", "Pedro"]
        self.agregar(*nombres)
        clientes = {n: self.registrar(n) for n in nombres}
        self.assertEqual(self.admin.post("/api/sorteo/").status_code, 201)

        recibidos = []
        for nombre, c in clientes.items():
            j = c.get("/api/mi-amigo/").json()
            self.assertTrue(j["sorteado"])
            self.assertNotEqual(j["amigo"]["nombre"], nombre)  # nadie se saca a sí mismo
            self.assertEqual(j["amigo"]["foto"], FOTO)
            recibidos.append(j["amigo"]["nombre"])
        self.assertEqual(sorted(recibidos), sorted(nombres))  # todos reciben exactamente uno

    def test_registro_despues_del_sorteo(self):
        self.agregar("Ana", "Luis", "Marta")
        self.admin.post("/api/sorteo/")
        c = self.registrar("Marta")
        self.assertIsNotNone(c.get("/api/mi-amigo/").json()["amigo"])

    def test_admin_participante_tambien_ve_su_amigo(self):
        self.admin.post("/api/participantes/", {"nombre": "Eliansito", "soy_yo": True}, format="json")
        self.agregar("Ana", "Luis")
        self.admin.post("/api/sorteo/")
        j = self.admin.get("/api/mi-amigo/").json()
        self.assertTrue(j["participa"])
        self.assertIn(j["amigo"]["nombre"], ["Ana", "Luis"])

    def test_admin_que_no_participa(self):
        j = self.admin.get("/api/mi-amigo/").json()
        self.assertFalse(j["participa"])

    def test_no_se_puede_modificar_tras_sortear_pero_si_cambiar_foto(self):
        self.agregar("Ana", "Luis", "Marta")
        self.admin.post("/api/sorteo/")
        self.assertEqual(self.admin.post("/api/sorteo/").status_code, 409)
        self.assertEqual(self.admin.post("/api/participantes/", {"nombre": "Zoe"}, format="json").status_code, 409)
        p = Participante.objects.first()
        self.assertEqual(self.admin.delete(f"/api/participantes/{p.id}/").status_code, 409)
        r = self.admin.patch(f"/api/participantes/{p.id}/", {"foto": FOTO}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_regenerar_codigo_invalida_el_anterior(self):
        self.agregar("Ana")
        p = Participante.objects.get(nombre="Ana")
        codigo_viejo = p.codigo_invitacion
        r = self.admin.post(f"/api/participantes/{p.id}/regenerar-codigo/")
        self.assertEqual(r.status_code, 200)
        codigo_nuevo = r.json()["codigo_invitacion"]
        self.assertNotEqual(codigo_viejo, codigo_nuevo)
        # El código viejo ya no sirve
        r_fail = self.anon.post(
            "/api/auth/registro/",
            {"nombre": "Ana", "codigo": codigo_viejo, "password": "clave_segura"},
            format="json",
        )
        self.assertEqual(r_fail.status_code, 400)
        # El nuevo sí funciona y luego deja de mostrarse en la lista del admin
        c = self.registrar("Ana", codigo=codigo_nuevo)
        self.assertEqual(c.post(f"/api/participantes/{p.id}/regenerar-codigo/").status_code, 403)
        self.assertEqual(self.admin.post(f"/api/participantes/{p.id}/regenerar-codigo/").status_code, 409)
        lista = self.admin.get("/api/participantes/").json()
        self.assertIsNone(lista[0]["codigo_invitacion"])

    def test_asignacion_oculta_en_django_admin_y_sin_cache(self):
        self.assertNotIn(Asignacion, django_admin.site._registry)
        self.agregar("Ana", "Luis", "Marta")
        c = self.registrar("Ana")
        self.admin.post("/api/sorteo/")
        r = c.get("/api/mi-amigo/")
        self.assertIn("no-store", r.headers.get("Cache-Control", ""))

    def test_reiniciar(self):
        self.agregar("Ana", "Luis", "Marta")
        self.admin.post("/api/sorteo/")
        self.assertEqual(self.admin.post("/api/sorteo/reiniciar/").json(), {"sorteado": False})
        self.assertEqual(Asignacion.objects.count(), 0)
