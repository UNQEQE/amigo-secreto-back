from django.urls import path

from . import views

urlpatterns = [
    # Sesión
    path("auth/registro/", views.RegistroView.as_view()),
    path("auth/login/", views.LoginView.as_view()),
    path("auth/logout/", views.LogoutView.as_view()),
    path("auth/yo/", views.YoView.as_view()),
    # Administrador
    path("participantes/", views.ParticipanteListView.as_view()),
    path("participantes/<int:pk>/", views.ParticipanteDetailView.as_view()),
    path("participantes/<int:pk>/regenerar-codigo/", views.RegenerarCodigoView.as_view()),
    path("sorteo/", views.SorteoView.as_view()),
    path("sorteo/reiniciar/", views.ReiniciarSorteoView.as_view()),
    # Cualquier persona con sesión
    path("sorteo/estado/", views.EstadoSorteoView.as_view()),
    path("mi-amigo/", views.MiAmigoView.as_view()),
]
