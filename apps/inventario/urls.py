from django.urls import path
from . import views

app_name = "inventario"

urlpatterns = [
    path("", views.lista_productos, name="productos"),
    path("nuevo/", views.producto_nuevo, name="producto_nuevo"),
    path("<int:pk>/editar/", views.producto_editar, name="producto_editar"),
    path("movimientos/", views.lista_movimientos, name="movimientos"),
    path("movimientos/nuevo/", views.movimiento_nuevo, name="movimiento_nuevo"),
    path("categorias/", views.lista_categorias, name="categorias"),
    path("exportar-csv/", views.exportar_csv, name="exportar_csv"),
]
