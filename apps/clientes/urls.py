from django.urls import path
from . import views

app_name = "clientes"

urlpatterns = [
    path("", views.lista_clientes, name="lista"),
    path("nueva/", views.cliente_nuevo, name="nuevo"),
    path("<int:pk>/", views.cliente_detalle, name="detalle"),
    path("<int:pk>/editar/", views.cliente_editar, name="editar"),
]
