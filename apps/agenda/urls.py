from django.urls import path
from . import views

app_name = "agenda"

urlpatterns = [
    path("calendario/", views.calendario_view, name="calendario"),
    path("agendar/", views.agendar_venta, name="agendar"),
    path("despacho/<int:pk>/", views.despacho_detalle, name="detalle"),
    path("despacho/<int:pk>/completar/", views.despacho_completar, name="completar"),
    path("despacho/<int:pk>/cancelar/", views.despacho_cancelar, name="cancelar"),
    path("despacho/<int:pk>/comprobante/", views.comprobante_view, name="comprobante"),
    path("facturas/", views.facturas_lista, name="facturas"),
    path("facturas/<int:pk>/editar/", views.factura_editar, name="factura_editar"),
    path("facturas/<int:pk>/pagada/", views.factura_marcar_pagada, name="factura_pagada"),
    path("facturas/exportar-csv/", views.exportar_facturas_csv, name="exportar_facturas_csv"),
    path("reportes/", views.reportes_view, name="reportes"),
]
