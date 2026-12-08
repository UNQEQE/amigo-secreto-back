# Amigo Secreto de Navidad (back end Django + NeonDB)

## 1. Crear la base de datos en Neon
1. Entra a https://neon.tech y crea un proyecto.
2. En el Dashboard pulsa **Connect** y copia la cadena de conexión (`postgresql://...?sslmode=require`).

## 2. Configurar el proyecto
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env             # Windows: copy .env.example .env

Edita `.env`: pega tu cadena de Neon en `DATABASE_URL` y genera una `SECRET_KEY`.

## 3. Crear tablas, el administrador y correr
    python manage.py migrate
    python manage.py createsuperuser     # este usuario es el ADMINISTRADOR
    python manage.py runserver           # http://localhost:8000

Si ya habías hecho `migrate` con la versión anterior, vuelve a ejecutarlo: se aplica la migración 0002.

## Cómo funciona
1. El **administrador** (superusuario) entra con el usuario/contraseña de `createsuperuser`,
   agrega a los participantes (nombre + foto) y pulsa "Realizar sorteo".
2. Cada participante entra a la página, va a **Crear cuenta** y escribe su nombre
   (igual que en la lista) y una contraseña. Puede hacerlo antes o después del sorteo.
3. Al iniciar sesión, cada persona ve solo a quién le regala, con su foto.
4. El administrador también puede participar: al agregarse marca "Este participante soy yo".

Seguridad: contraseñas con hash de Django, API con token, solo el admin puede ver la lista
y sortear, y cada persona solo puede consultar su propio resultado. Login y registro
tienen límite de 30 intentos por minuto.

## Endpoints
| Método | URL                          | Quién        | Respuesta |
|--------|------------------------------|--------------|-----------|
| POST   | /api/auth/registro/          | público      | { token, usuario } |
| POST   | /api/auth/login/             | público      | { token, usuario } |
| POST   | /api/auth/logout/            | con sesión   | 204 |
| GET    | /api/auth/yo/                | con sesión   | usuario |
| GET    | /api/participantes/          | admin        | [{ id, nombre, foto, registrado }] |
| POST   | /api/participantes/          | admin        | { id, nombre, foto, registrado } |
| PATCH  | /api/participantes/<id>/     | admin        | participante actualizado |
| DELETE | /api/participantes/<id>/     | admin        | 204 |
| POST   | /api/sorteo/                 | admin        | { sorteado: true } |
| POST   | /api/sorteo/reiniciar/       | admin        | { sorteado: false } |
| GET    | /api/sorteo/estado/          | con sesión   | { sorteado } |
| GET    | /api/mi-amigo/               | con sesión   | { participa, sorteado, amigo: { id, nombre, foto } } |

Las peticiones con sesión llevan la cabecera `Authorization: Token <token>`.
Errores: `{ "detail": "mensaje" }` con status 400, 401, 403, 404 o 409.
Las fotos se guardan en la base de datos (Neon) como texto base64, ya reducidas por el front.

## Pruebas
    python manage.py test
