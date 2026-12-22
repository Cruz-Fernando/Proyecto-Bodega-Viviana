"""Rutas principales de Nutri Bolt."""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from django.views.generic import RedirectView


def healthcheck(_request):
    return JsonResponse({"status": "ok", "app": "Nutri Bolt"})


urlpatterns = [
    path("salud/", healthcheck, name="healthcheck"),
    path("admin/", admin.site.urls),
    path("", RedirectView.as_view(pattern_name="usuarios:dashboard"), name="home"),
    path("", include("apps.usuarios.urls")),
    path("clientes/", include("apps.clientes.urls")),
    path("inventario/", include("apps.inventario.urls")),
    path("agenda/", include("apps.agenda.urls")),
    path("facturacion/", include("apps.facturacion.urls")),
]
