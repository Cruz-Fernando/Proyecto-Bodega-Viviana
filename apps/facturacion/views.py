import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.agenda.models import Factura
from apps.usuarios.permissions import modulo_requerido

from .forms import RecordatorioForm
from .models import RecordatorioFacturacion


def _resumen_kpis():
    hoy = timezone.localdate()
    todas_fac = Factura.objects.exclude(estado="anulada")
    total_facturado = todas_fac.aggregate(t=Sum("total"))["t"] or Decimal("0.00")
    total_cobrado = todas_fac.filter(estado="pagada").aggregate(t=Sum("total"))["t"] or Decimal("0.00")
    total_por_cobrar = todas_fac.filter(estado__in=["pendiente", "emitida"]).aggregate(t=Sum("total"))["t"] or Decimal("0.00")
    count_pendientes = todas_fac.filter(estado__in=["pendiente", "emitida"]).count()

    activos = RecordatorioFacturacion.objects.filter(estado__in=["pendiente", "avisado"])
    rec_vencidos = activos.filter(fecha_cobro__lt=hoy).count()
    rec_hoy = activos.filter(fecha_cobro=hoy).count()
    rec_proximos = activos.filter(fecha_cobro__range=(hoy, hoy + timedelta(days=7))).count()
    return {
        "total_facturado": total_facturado,
        "total_cobrado": total_cobrado,
        "total_por_cobrar": total_por_cobrar,
        "count_pendientes": count_pendientes,
        "rec_vencidos": rec_vencidos,
        "rec_hoy": rec_hoy,
        "rec_proximos": rec_proximos,
        "rec_urgentes": rec_vencidos + rec_hoy,
    }


@login_required
@modulo_requerido("facturacion")
def panel_facturas(request):
    estado = (request.GET.get("estado") or "").strip()
    q = (request.GET.get("q") or "").strip()
    desde = (request.GET.get("desde") or "").strip()
    hasta = (request.GET.get("hasta") or "").strip()

    facturas = (
        Factura.objects.select_related("cliente", "despacho", "despacho__vendedor")
        .prefetch_related("despacho__items__producto", "recordatorios")
    )
    if estado in ("pendiente", "emitida", "pagada", "anulada"):
        facturas = facturas.filter(estado=estado)
    if desde:
        facturas = facturas.filter(fecha_emision__gte=desde)
    if hasta:
        facturas = facturas.filter(fecha_emision__lte=hasta)
    if q:
        facturas = facturas.filter(
            Q(numero__icontains=q)
            | Q(cliente__nombre__icontains=q)
            | Q(cliente__nit__icontains=q)
            | Q(despacho__items__producto__nombre__icontains=q)
        ).distinct()

    ctx = {
        "pagina": "facturas",
        "tab": "facturas",
        "facturas": facturas,
        "estado_sel": estado,
        "q": q,
        "desde": desde,
        "hasta": hasta,
        **_resumen_kpis(),
    }
    return render(request, "facturacion/panel.html", ctx)


@login_required
@modulo_requerido("facturacion")
def lista_recordatorios(request):
    hoy = timezone.localdate()
    filtro = (request.GET.get("filtro") or "").strip()
    tipo = (request.GET.get("tipo") or "").strip()
    q = (request.GET.get("q") or "").strip()

    recordatorios = RecordatorioFacturacion.objects.select_related("cliente", "factura", "creado_por")

    if filtro == "vencidos":
        recordatorios = recordatorios.filter(estado__in=["pendiente", "avisado"], fecha_cobro__lt=hoy)
    elif filtro == "hoy":
        recordatorios = recordatorios.filter(estado__in=["pendiente", "avisado"], fecha_cobro=hoy)
    elif filtro == "proximos":
        recordatorios = recordatorios.filter(
            estado__in=["pendiente", "avisado"],
            fecha_cobro__range=(hoy, hoy + timedelta(days=7)),
        )
    elif filtro in ("pendiente", "avisado", "cobrado", "cancelado"):
        recordatorios = recordatorios.filter(estado=filtro)

    if tipo in ("cobro", "venta", "seguimiento"):
        recordatorios = recordatorios.filter(tipo=tipo)
    if q:
        recordatorios = recordatorios.filter(
            Q(cliente__nombre__icontains=q)
            | Q(titulo__icontains=q)
            | Q(nota__icontains=q)
            | Q(factura__numero__icontains=q)
        )

    ctx = {
        "pagina": "recordatorios",
        "tab": "recordatorios",
        "recordatorios": recordatorios,
        "filtro_sel": filtro,
        "tipo_sel": tipo,
        "q": q,
        "hoy": hoy,
        **_resumen_kpis(),
    }
    return render(request, "facturacion/recordatorios_lista.html", ctx)


@login_required
@modulo_requerido("facturacion")
def recordatorio_nuevo(request):
    initial = {}
    factura_id = request.GET.get("factura")
    cliente_id = request.GET.get("cliente")
    tipo_q = request.GET.get("tipo")

    if tipo_q in ("cobro", "venta", "seguimiento"):
        initial["tipo"] = tipo_q

    if factura_id and factura_id.isdigit():
        fac = Factura.objects.select_related("cliente", "despacho").filter(pk=int(factura_id)).first()
        if fac:
            initial.update({
                "factura": fac.pk,
                "cliente": fac.cliente_id,
                "tipo": "cobro",
                "titulo": f"Cobro factura {fac.numero}",
                "fecha_venta": fac.fecha_emision,
                "fecha_cobro": fac.fecha_entrega,
                "monto": fac.total,
                "medio_pago": fac.medio_pago,
                "prioridad": "alta",
            })
    elif cliente_id and cliente_id.isdigit():
        initial["cliente"] = int(cliente_id)

    form = RecordatorioForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        rec = form.save(commit=False)
        rec.creado_por = request.user
        rec.save()
        messages.success(request, f"Recordatorio creado para «{rec.cliente.nombre}» ({rec.fecha_cobro.strftime('%d/%m/%Y')}).")
        return redirect("facturacion:recordatorios")

    return render(
        request,
        "facturacion/recordatorio_form.html",
        {"pagina": "recordatorios", "tab": "recordatorios", "form": form, "titulo": "Nuevo recordatorio de facturación"},
    )


@login_required
@modulo_requerido("facturacion")
def recordatorio_editar(request, pk):
    rec = get_object_or_404(RecordatorioFacturacion, pk=pk)
    form = RecordatorioForm(request.POST or None, instance=rec)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Recordatorio de «{rec.cliente.nombre}» actualizado.")
        return redirect("facturacion:recordatorios")

    return render(
        request,
        "facturacion/recordatorio_form.html",
        {"pagina": "recordatorios", "tab": "recordatorios", "form": form, "titulo": f"Editar recordatorio: {rec.cliente.nombre}", "recordatorio": rec},
    )


@login_required
@modulo_requerido("facturacion")
def recordatorio_estado(request, pk, nuevo_estado):
    rec = get_object_or_404(RecordatorioFacturacion, pk=pk)
    if request.method == "POST" and nuevo_estado in ("avisado", "cobrado", "pendiente", "cancelado"):
        rec.estado = nuevo_estado
        rec.save(update_fields=["estado"])
        if nuevo_estado == "cobrado" and rec.factura_id and rec.factura.estado in ("pendiente", "emitida"):
            rec.factura.estado = "pagada"
            rec.factura.save(update_fields=["estado"])
            messages.success(request, f"Recordatorio cobrado y factura {rec.factura.numero} marcada como pagada.")
        else:
            messages.success(request, f"Recordatorio actualizado a «{rec.get_estado_display()}».")
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("facturacion:recordatorios")


@login_required
@modulo_requerido("facturacion")
def recordatorio_eliminar(request, pk):
    rec = get_object_or_404(RecordatorioFacturacion, pk=pk)
    if request.method == "POST":
        empresa = rec.cliente.nombre
        rec.delete()
        messages.info(request, f"Recordatorio de «{empresa}» eliminado.")
        return redirect("facturacion:recordatorios")
    return render(
        request,
        "usuarios/confirmar_eliminar.html",
        {
            "pagina": "recordatorios",
            "titulo": "Eliminar recordatorio",
            "mensaje": f"¿Seguro que deseas eliminar el recordatorio «{rec.titulo}» de {rec.cliente.nombre}?",
            "volver_url": "facturacion:recordatorios",
        },
    )


def _filas_recordatorios():
    enc = ["Empresa Cliente", "NIT", "Factura", "Tipo", "Concepto", "Fecha Venta", "Fecha Cobro", "Monto", "Medio Pago", "Prioridad", "Estado", "Nota"]
    filas = [
        [
            r.cliente.nombre,
            r.cliente.nit,
            r.factura.numero if r.factura_id else "",
            r.get_tipo_display(),
            r.titulo,
            r.fecha_venta.isoformat() if r.fecha_venta else "",
            r.fecha_cobro.isoformat(),
            r.monto,
            r.get_medio_pago_display(),
            r.get_prioridad_display(),
            r.situacion_label,
            r.nota,
        ]
        for r in RecordatorioFacturacion.objects.select_related("cliente", "factura")
    ]
    return enc, filas


@login_required
@modulo_requerido("facturacion")
def exportar_recordatorios_csv(request):
    enc, filas = _filas_recordatorios()
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(enc)
    for fila in filas:
        writer.writerow([f"{v:.2f}" if isinstance(v, Decimal) else v for v in fila])
    resp = HttpResponse(buf.getvalue().encode("utf-8"), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="nutri-bolt-recordatorios-{timezone.localdate().isoformat()}.csv"'
    return resp


@login_required
@modulo_requerido("facturacion")
def exportar_recordatorios_excel(request):
    enc, filas = _filas_recordatorios()
    wb = Workbook()
    ws = wb.active
    ws.title = "Recordatorios"
    ws.append(enc)
    hfill = PatternFill(start_color="124026", end_color="124026", fill_type="solid")
    hfont = Font(color="FFFFFF", bold=True, size=11)
    for col in range(1, len(enc) + 1):
        c = ws.cell(row=1, column=col)
        c.fill = hfill
        c.font = hfont
        c.alignment = Alignment(horizontal="left", vertical="center")
    ws.freeze_panes = "A2"
    for fila in filas:
        ws.append([float(v) if isinstance(v, Decimal) else v for v in fila])
    for col_idx, titulo in enumerate(enc, start=1):
        max_len = len(titulo)
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
            cell = row[0]
            if titulo == "Monto" and isinstance(cell.value, (int, float)):
                cell.number_format = '"$"#,##0.00'
            max_len = max(max_len, len(str(cell.value or "")))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(44, max(12, max_len + 4))
    bio = io.BytesIO()
    wb.save(bio)
    resp = HttpResponse(
        bio.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    resp["Content-Disposition"] = f'attachment; filename="nutri-bolt-recordatorios-{timezone.localdate().isoformat()}.xlsx"'
    return resp
