from django.urls import path
from . import views

app_name = "facturacion"

urlpatterns = [
    path("", views.panel_facturas, name="facturas"),
    path("recordatorios/", views.lista_recordatorios, name="recordatorios"),
    path("recordatorios/nuevo/", views.recordatorio_nuevo, name="recordatorio_nuevo"),
    path("recordatorios/<int:pk>/editar/", views.recordatorio_editar, name="recordatorio_editar"),
    path("recordatorios/<int:pk>/estado/<str:nuevo_estado>/", views.recordatorio_estado, name="recordatorio_estado"),
    path("recordatorios/<int:pk>/eliminar/", views.recordatorio_eliminar, name="recordatorio_eliminar"),
    path("recordatorios/exportar-csv/", views.exportar_recordatorios_csv, name="recordatorios_csv"),
    path("recordatorios/exportar-excel/", views.exportar_recordatorios_excel, name="recordatorios_excel"),
]
