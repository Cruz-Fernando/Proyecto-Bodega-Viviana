import csv
from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.inventario.models import MovimientoInventario, Producto
from apps.usuarios.models import Usuario
from apps.usuarios.permissions import filtro_vendedores, modulo_requerido

from .calendario import (
    DIAS_CORTO,
    construir_dia,
    construir_horas,
    construir_mes,
    construir_semana,
    titulo_periodo,
)
from .forms import DespachoForm, FacturaEditarForm
from .models import DespachoVenta, Factura, ItemDespacho


def _parse_fecha(raw):
    try:
        return date.fromisoformat(raw) if raw else timezone.localdate()
    except ValueError:
        return timezone.localdate()


def _descontar_stock_despacho(despacho, usuario):
    if despacho.stock_descontado:
        return True, ""
    items = list(despacho.items.select_related("producto"))
    for item in items:
        prod = Producto.objects.select_for_update().get(pk=item.producto_id)
        if item.cantidad > prod.stock:
            return False, f"Stock insuficiente para «{prod.nombre}» (disponible: {prod.stock} {prod.unidad}, requerido: {item.cantidad})."
    for item in items:
        prod = Producto.objects.select_for_update().get(pk=item.producto_id)
        prev = prod.stock
        prod.stock = prev - item.cantidad
        prod.save(update_fields=["stock", "actualizado"])
        MovimientoInventario.objects.create(
            producto=prod,
            tipo="SALIDA",
            cantidad=item.cantidad,
            stock_anterior=prev,
            stock_nuevo=prod.stock,
            usuario=usuario,
            observacion=f"Entrega agendada #{despacho.pk} · {despacho.cliente.nombre}",
        )
    despacho.stock_descontado = True
    return True, ""


def _devolver_stock_despacho(despacho, usuario):
    if not despacho.stock_descontado:
        return
    for item in despacho.items.select_related("producto"):
        prod = Producto.objects.select_for_update().get(pk=item.producto_id)
        prev = prod.stock
        prod.stock = prev + item.cantidad
        prod.save(update_fields=["stock", "actualizado"])
        MovimientoInventario.objects.create(
            producto=prod,
            tipo="ENTRADA",
            cantidad=item.cantidad,
            stock_anterior=prev,
            stock_nuevo=prod.stock,
            usuario=usuario,
            observacion=f"Devolución por cancelación despacho #{despacho.pk} · {despacho.cliente.nombre}",
        )
    despacho.stock_descontado = False


@login_required
@modulo_requerido("calendario")
def calendario_view(request):
    vista = request.GET.get("vista", "mes")
    if vista not in ("dia", "semana", "mes"):
        vista = "mes"
    fecha_ref = _parse_fecha(request.GET.get("fecha"))
    vendedor_id = (request.GET.get("vendedor") or "").strip()

    if vista == "dia":
        desde = hasta = fecha_ref
        prev_fecha = fecha_ref - timedelta(days=1)
        next_fecha = fecha_ref + timedelta(days=1)
    elif vista == "semana":
        lunes = fecha_ref - timedelta(days=fecha_ref.weekday())
        desde, hasta = lunes, lunes + timedelta(days=6)
        prev_fecha = fecha_ref - timedelta(days=7)
        next_fecha = fecha_ref + timedelta(days=7)
    else:
        primer_dia = fecha_ref.replace(day=1)
        desde = primer_dia - timedelta(days=7)
        hasta = primer_dia + timedelta(days=40)
        prev_fecha = (primer_dia - timedelta(days=1)).replace(day=1)
        next_fecha = (primer_dia + timedelta(days=32)).replace(day=1)

    qs = (
        DespachoVenta.objects.filter(fecha__range=(desde, hasta))
        .select_related("cliente", "vendedor")
        .prefetch_related("items", "facturas")
    )
    if vendedor_id.isdigit():
        qs = qs.filter(vendedor_id=int(vendedor_id))
    despachos = list(qs)

    ctx = {
        "pagina": "calendario",
        "vista": vista,
        "fecha_ref": fecha_ref,
        "hoy": timezone.localdate(),
        "prev_fecha": prev_fecha.isoformat(),
        "next_fecha": next_fecha.isoformat(),
        "horas": construir_horas(),
        "dias_corto": DIAS_CORTO,
        "vendedores": Usuario.objects.filter(filtro_vendedores()).order_by("nombre_completo"),
        "vendedor_sel": vendedor_id,
        "puede_agendar": request.user.tiene_modulo("agendar_venta"),
    }

    if vista == "semana":
        lunes, domingo, dias = construir_semana(fecha_ref, despachos)
        ctx["dias"] = dias
        ctx["titulo_periodo"] = titulo_periodo("semana", fecha_ref, lunes, domingo)
    elif vista == "dia":
        ctx["dia_data"] = construir_dia(fecha_ref, despachos)
        ctx["titulo_periodo"] = titulo_periodo("dia", fecha_ref)
    else:
        ctx["semanas"] = construir_mes(fecha_ref, despachos)
        ctx["titulo_periodo"] = titulo_periodo("mes", fecha_ref)

    return render(request, "agenda/calendario.html", ctx)


@login_required
@modulo_requerido("agendar_venta")
def agendar_venta(request):
    initial = {}
    if request.GET.get("fecha"):
        initial["fecha"] = request.GET.get("fecha")
    if request.GET.get("cliente") and request.GET.get("cliente").isdigit():
        initial["cliente"] = int(request.GET.get("cliente"))

    form = DespachoForm(request.POST or None, initial=initial, usuario_actual=request.user)
    productos = list(Producto.objects.filter(activo=True).select_related("categoria").order_by("nombre"))

    if request.method == "POST" and form.is_valid():
        prod_ids = request.POST.getlist("item_producto")
        cantidades = request.POST.getlist("item_cantidad")
        precios = request.POST.getlist("item_precio")

        lineas = []
        for pid, qty_raw, price_raw in zip(prod_ids, cantidades, precios):
            if not pid or not pid.isdigit():
                continue
            try:
                qty = int(qty_raw)
                price = Decimal(str(price_raw).replace(",", "."))
            except Exception:
                continue
            if qty <= 0 or price < 0:
                continue
            lineas.append((int(pid), qty, price))

        if not lineas:
            messages.error(request, "Agrega al menos un producto con cantidad válida para programar la venta.")
        else:
            with transaction.atomic():
                despacho = form.save()
                total = Decimal("0.00")
                for pid, qty, price in lineas:
                    prod = get_object_or_404(Producto, pk=pid)
                    item = ItemDespacho.objects.create(
                        despacho=despacho,
                        producto=prod,
                        cantidad=qty,
                        precio_unitario=price,
                    )
                    total += item.subtotal

                Factura.objects.create(
                    numero=Factura.generar_numero(),
                    despacho=despacho,
                    cliente=despacho.cliente,
                    fecha_entrega=despacho.fecha,
                    medio_pago=form.cleaned_data["medio_pago"],
                    estado=form.cleaned_data["estado_factura"],
                    total=total,
                    notas=despacho.observaciones[:255],
                )
            messages.success(
                request,
                f"Venta agendada para «{despacho.cliente.nombre}» el {despacho.fecha.strftime('%d/%m/%Y')} y factura generada.",
            )
            return redirect("agenda:detalle", pk=despacho.pk)

    return render(
        request,
        "agenda/agendar_form.html",
        {
            "pagina": "agendar",
            "form": form,
            "productos": productos,
        },
    )


@login_required
@modulo_requerido("calendario", "agendar_venta", "facturacion")
def despacho_detalle(request, pk):
    despacho = get_object_or_404(
        DespachoVenta.objects.select_related("cliente", "vendedor").prefetch_related("items__producto__categoria", "facturas"),
        pk=pk,
    )
    factura = despacho.factura_principal
    return render(
        request,
        "agenda/despacho_detalle.html",
        {
            "pagina": "calendario",
            "despacho": despacho,
            "factura": factura,
            "puede_gestionar": request.user.tiene_modulo("agendar_venta"),
            "puede_facturar": request.user.tiene_modulo("facturacion"),
        },
    )


@login_required
@modulo_requerido("agendar_venta")
def despacho_completar(request, pk):
    despacho = get_object_or_404(DespachoVenta, pk=pk)
    if request.method == "POST":
        if despacho.estado == "cancelada":
            messages.error(request, "No se puede completar una entrega cancelada.")
            return redirect("agenda:detalle", pk=pk)
        with transaction.atomic():
            ok, err = _descontar_stock_despacho(despacho, request.user)
            if not ok:
                messages.error(request, err)
                return redirect("agenda:detalle", pk=pk)
            despacho.estado = "completada"
            despacho.save(update_fields=["estado", "stock_descontado"])
        messages.success(request, "Entrega marcada como completada y stock descontado del inventario.")
    return redirect("agenda:detalle", pk=pk)


@login_required
@modulo_requerido("agendar_venta")
def despacho_cancelar(request, pk):
    despacho = get_object_or_404(DespachoVenta, pk=pk)
    if request.method == "POST":
        motivo = (request.POST.get("motivo") or "Cancelado por usuario").strip()
        with transaction.atomic():
            _devolver_stock_despacho(despacho, request.user)
            despacho.estado = "cancelada"
            despacho.motivo_cancelacion = motivo[:255]
            despacho.save(update_fields=["estado", "motivo_cancelacion", "stock_descontado"])
            despacho.facturas.filter(estado__in=["pendiente", "emitida"]).update(estado="anulada")
        messages.info(request, "Despacho cancelado (y stock devuelto si ya se había descontado).")
    return redirect("agenda:detalle", pk=pk)


@login_required
@modulo_requerido("facturacion", "calendario")
def comprobante_view(request, pk):
    despacho = get_object_or_404(
        DespachoVenta.objects.select_related("cliente", "vendedor").prefetch_related("items__producto", "facturas"),
        pk=pk,
    )
    factura = despacho.factura_principal
    return render(
        request,
        "agenda/comprobante.html",
        {"despacho": despacho, "factura": factura},
    )


@login_required
@modulo_requerido("facturacion")
def facturas_lista(request):
    estado = (request.GET.get("estado") or "").strip()
    q = (request.GET.get("q") or "").strip()

    facturas = Factura.objects.select_related("cliente", "despacho", "despacho__vendedor").prefetch_related("despacho__items__producto")
    if estado in ("pendiente", "emitida", "pagada", "anulada"):
        facturas = facturas.filter(estado=estado)
    if q:
        facturas = facturas.filter(
            Q(numero__icontains=q)
            | Q(cliente__nombre__icontains=q)
            | Q(despacho__items__producto__nombre__icontains=q)
        ).distinct()

    todas = Factura.objects.exclude(estado="anulada")
    total_facturado = todas.aggregate(t=Sum("total"))["t"] or Decimal("0.00")
    total_cobrado = todas.filter(estado="pagada").aggregate(t=Sum("total"))["t"] or Decimal("0.00")
    total_pendiente = todas.filter(estado__in=["pendiente", "emitida"]).aggregate(t=Sum("total"))["t"] or Decimal("0.00")

    return render(
        request,
        "agenda/facturas_lista.html",
        {
            "pagina": "facturas",
            "facturas": facturas,
            "estado_sel": estado,
            "q": q,
            "total_facturado": total_facturado,
            "total_cobrado": total_cobrado,
            "total_pendiente": total_pendiente,
            "count_pendientes": todas.filter(estado__in=["pendiente", "emitida"]).count(),
        },
    )


@login_required
@modulo_requerido("facturacion")
def factura_editar(request, pk):
    factura = get_object_or_404(Factura.objects.select_related("cliente", "despacho"), pk=pk)
    form = FacturaEditarForm(request.POST or None, instance=factura)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Factura {factura.numero} actualizada.")
        return redirect("agenda:facturas")
    return render(
        request,
        "agenda/factura_form.html",
        {"pagina": "facturas", "form": form, "factura": factura},
    )


@login_required
@modulo_requerido("facturacion")
def factura_marcar_pagada(request, pk):
    factura = get_object_or_404(Factura, pk=pk)
    if request.method == "POST" and factura.estado != "anulada":
        factura.estado = "pagada"
        factura.save(update_fields=["estado"])
        messages.success(request, f"Factura {factura.numero} marcada como pagada.")
    return redirect(request.POST.get("next") or "agenda:facturas")


@login_required
@modulo_requerido("facturacion")
def exportar_facturas_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="nutri-bolt-facturacion.csv"'
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["Factura", "Empresa Cliente", "Productos", "Fecha Emisión", "Fecha Entrega", "Medio Pago", "Estado Factura", "Total"])
    for f in Factura.objects.select_related("cliente", "despacho").prefetch_related("despacho__items__producto"):
        prods = ", ".join(f"{it.cantidad}× {it.producto.nombre}" for it in f.despacho.items.all())
        writer.writerow([
            f.numero,
            f.cliente.nombre,
            prods,
            f.fecha_emision.isoformat(),
            f.fecha_entrega.isoformat(),
            f.get_medio_pago_display(),
            f.get_estado_display(),
            f"{f.total:.2f}",
        ])
    return response


@login_required
@modulo_requerido("reportes")
def reportes_view(request):
    facturas_validas = Factura.objects.exclude(estado="anulada").select_related("cliente", "despacho__vendedor")
    total_facturado = facturas_validas.aggregate(t=Sum("total"))["t"] or Decimal("0.00")
    total_pagado = facturas_validas.filter(estado="pagada").aggregate(t=Sum("total"))["t"] or Decimal("0.00")
    total_por_cobrar = facturas_validas.filter(estado__in=["pendiente", "emitida"]).aggregate(t=Sum("total"))["t"] or Decimal("0.00")

    por_empresa_map = {}
    por_vendedor_map = {}
    for f in facturas_validas:
        por_empresa_map[f.cliente.nombre] = por_empresa_map.get(f.cliente.nombre, Decimal("0.00")) + f.total
        vend = f.despacho.vendedor.nombre_completo
        por_vendedor_map[vend] = por_vendedor_map.get(vend, Decimal("0.00")) + f.total

    top_empresas = sorted(por_empresa_map.items(), key=lambda x: x[1], reverse=True)
    top_vendedores = sorted(por_vendedor_map.items(), key=lambda x: x[1], reverse=True)
    max_emp = top_empresas[0][1] if top_empresas else Decimal("1")
    max_vend = top_vendedores[0][1] if top_vendedores else Decimal("1")

    top_empresas_ctx = [{"nombre": k, "total": v, "pct": round((v / max_emp) * 100)} for k, v in top_empresas]
    top_vendedores_ctx = [{"nombre": k, "total": v, "pct": round((v / max_vend) * 100)} for k, v in top_vendedores]

    return render(
        request,
        "agenda/reportes.html",
        {
            "pagina": "reportes",
            "total_facturado": total_facturado,
            "total_pagado": total_pagado,
            "total_por_cobrar": total_por_cobrar,
            "top_empresas": top_empresas_ctx,
            "top_vendedores": top_vendedores_ctx,
            "total_entregas": DespachoVenta.objects.filter(estado="completada").count(),
            "entregas_programadas": DespachoVenta.objects.filter(estado="programada").count(),
        },
    )
