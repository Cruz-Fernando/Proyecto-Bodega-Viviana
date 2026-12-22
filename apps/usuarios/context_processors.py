"""Contadores globales para la barra lateral."""

from apps.inventario.models import Producto


def contexto_app(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    alertas_stock = Producto.objects.filter(activo=True, stock__lte=models_f_min()).count()
    from apps.agenda.models import Factura
    facturas_pendientes = Factura.objects.filter(estado__in=["pendiente", "emitida"]).count()
    return {
        "nav_alertas_stock": alertas_stock,
        "nav_facturas_pendientes": facturas_pendientes,
    }


def models_f_min():
    from django.db.models import F
    return F("stock_minimo")
