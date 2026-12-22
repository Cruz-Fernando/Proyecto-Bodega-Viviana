"""Contadores globales para la barra lateral."""

from django.db.models import F
from django.utils import timezone

from apps.inventario.models import Producto


def contexto_app(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    alertas_stock = Producto.objects.filter(activo=True, stock__lte=F("stock_minimo")).count()
    from apps.agenda.models import Factura
    from apps.facturacion.models import RecordatorioFacturacion
    facturas_pendientes = Factura.objects.filter(estado__in=["pendiente", "emitida"]).count()
    hoy = timezone.localdate()
    recordatorios_urgentes = RecordatorioFacturacion.objects.filter(
        estado__in=["pendiente", "avisado"],
        fecha_cobro__lte=hoy,
    ).count()
    return {
        "nav_alertas_stock": alertas_stock,
        "nav_facturas_pendientes": facturas_pendientes,
        "nav_recordatorios_urgentes": recordatorios_urgentes,
    }
