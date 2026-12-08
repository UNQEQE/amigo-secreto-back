import os

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("api/", include("sorteo.urls")),
]

# En producción /admin/ queda desactivado por defecto para reducir superficie de ataque.
# Si alguna vez necesitas activarlo en Render, define la variable ADMIN_URL con una ruta secreta.
_admin_url = os.environ.get("ADMIN_URL", "").strip().strip("/")
if _admin_url:
    urlpatterns.insert(0, path(f"{_admin_url}/", admin.site.urls))
elif settings.DEBUG:
    urlpatterns.insert(0, path("admin/", admin.site.urls))
