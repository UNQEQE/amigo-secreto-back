from rest_framework.permissions import BasePermission


class EsAdmin(BasePermission):
    """Solo superusuarios o administradores (is_staff)."""

    message = "Solo el administrador puede hacer esto."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and (u.is_staff or u.is_superuser))
