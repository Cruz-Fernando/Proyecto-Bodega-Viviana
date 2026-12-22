"""
Exportación y respaldos completos en CSV y Excel (.xlsx) para Nutri Bolt.
"""

import csv
import io
import zipfile
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.agenda.models import DespachoVenta, Factura
from apps.clientes.models import EmpresaCliente
from apps.inventario.models import Categoria, MovimientoInventario, Producto

from .models import Usuario
from .permissions import modulo_requerido, rol_requerido

HEADER_FILL = PatternFill(start_color="124026", end_color="124026", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
ZEBRA_FILL = PatternFill(start_color="F4F8F3", end_color="F4F8F3", fill_type="solid")


def _valor_celda(val):
    if isinstance(val, Decimal):
        return float(val)
    if val is None:
        return ""
    return val


def _escribir_hoja(ws, encabezados, filas):
    ws.append(encabezados)
    for col_idx in range(1, len(encabezados) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"

    for r_idx, fila in enumerate(filas, start=2):
        ws.append([_valor_celda(v) for v in fila])
        if r_idx % 2 == 1:
            for col_idx in range(1, len(encabezados) + 1):
                ws.cell(row=r_idx, column=col_idx).fill = ZEBRA_FILL

    # Ajuste automático de ancho de columnas y formato moneda en columnas de precio/valor/total
    for col_idx, enc in enumerate(encabezados, start=1):
        enc_lower = str(enc).lower()
        es_moneda = any(k in enc_lower for k in ("precio", "valor", "total"))
        max_len = len(str(enc))
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
            cell = row[0]
            if es_moneda and isinstance(cell.value, (int, float)):
                cell.number_format = '"$"#,##0.00'
            txt = str(cell.value or "")
            if len(txt) > max_len:
                max_len = len(txt)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(48, max(12, max_len + 4))


def _csv_bytes(encabezados, filas):
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(encabezados)
    for fila in filas:
        writer.writerow([f"{v:.2f}" if isinstance(v, Decimal) else ("" if v is None else v) for v in fila])
    return buf.getvalue().encode("utf-8")


def _dataset_productos():
    enc = ["SKU", "Línea", "Producto", "Categoría", "Stock", "Stock Mínimo", "Unidad", "Precio Mayorista", "Valor Total", "Proveedor", "Ubicación", "Estado"]
    filas = [
        [
            p.sku, p.categoria.get_linea_display(), p.nombre, p.categoria.nombre,
            p.stock, p.stock_minimo, p.unidad, p.precio_venta, p.valor_total,
            p.proveedor, p.ubicacion, p.estado_label,
        ]
        for p in Producto.objects.select_related("categoria").filter(activo=True)
    ]
    return "Productos", enc, filas


def _dataset_categorias():
    enc = ["ID", "Categoría", "Línea", "Descripción", "Productos Activos"]
    filas = [
        [c.pk, c.nombre, c.get_linea_display(), c.descripcion, c.productos.filter(activo=True).count()]
        for c in Categoria.objects.all()
    ]
    return "Categorías", enc, filas


def _dataset_kardex():
    enc = ["Fecha", "SKU", "Producto", "Tipo", "Cantidad", "Stock Anterior", "Stock Nuevo", "Responsable", "Observación"]
    filas = [
        [
            m.fecha.strftime("%Y-%m-%d %H:%M"), m.producto.sku, m.producto.nombre,
            m.get_tipo_display(), m.cantidad, m.stock_anterior, m.stock_nuevo,
            m.usuario.nombre_completo if m.usuario else "Sistema", m.observacion,
        ]
        for m in MovimientoInventario.objects.select_related("producto", "usuario")
    ]
    return "Kardex", enc, filas


def _dataset_clientes():
    enc = ["ID", "Empresa", "Tipo", "NIT / RUC", "Contacto", "Teléfono", "Correo", "Dirección", "Ciudad", "Activo", "Notas"]
    filas = [
        [
            c.pk, c.nombre, c.get_tipo_display(), c.nit, c.contacto, c.telefono,
            c.correo, c.direccion, c.ciudad, "Sí" if c.activo else "No", c.notas,
        ]
        for c in EmpresaCliente.objects.all()
    ]
    return "Empresas Clientes", enc, filas


def _dataset_despachos():
    enc = ["ID", "Fecha", "Hora Inicio", "Hora Fin", "Empresa Cliente", "Tipo", "Vendedor", "Estado", "Productos", "Total", "Dirección", "Observaciones"]
    filas = []
    for d in DespachoVenta.objects.select_related("cliente", "vendedor").prefetch_related("items__producto"):
        prods = ", ".join(f"{it.cantidad}× {it.producto.nombre}" for it in d.items.all())
        filas.append([
            d.pk, d.fecha.isoformat(), d.hora_inicio.strftime("%H:%M"), d.hora_fin.strftime("%H:%M"),
            d.cliente.nombre, d.get_tipo_display(), d.vendedor.nombre_completo,
            "Atrasada" if d.esta_atrasada else d.get_estado_display(),
            prods, d.total_items, d.direccion_entrega, d.observaciones,
        ])
    return "Despachos y Agenda", enc, filas


def _dataset_facturas():
    enc = ["Factura", "Empresa Cliente", "Vendedor", "Productos", "Fecha Emisión", "Fecha Entrega", "Medio Pago", "Estado Factura", "Total", "Notas"]
    filas = []
    for f in Factura.objects.select_related("cliente", "despacho", "despacho__vendedor").prefetch_related("despacho__items__producto"):
        prods = ", ".join(f"{it.cantidad}× {it.producto.nombre}" for it in f.despacho.items.all())
        filas.append([
            f.numero, f.cliente.nombre, f.despacho.vendedor.nombre_completo, prods,
            f.fecha_emision.isoformat(), f.fecha_entrega.isoformat(),
            f.get_medio_pago_display(), f.get_estado_display(), f.total, f.notas,
        ])
    return "Facturas", enc, filas


def _dataset_usuarios():
    enc = ["Usuario", "Nombre Completo", "Rol", "Correo", "Teléfono", "Estado", "Fecha Creación"]
    filas = [
        [
            u.username, u.nombre_completo, u.id_rol.nombre_rol if u.id_rol else "",
            u.email, u.telefono, u.get_estado_display(), u.fecha_creacion.isoformat(),
        ]
        for u in Usuario.objects.select_related("id_rol").all()
    ]
    return "Usuarios y Roles", enc, filas


def _dataset_recordatorios():
    from apps.facturacion.models import RecordatorioFacturacion
    enc = ["Empresa Cliente", "NIT", "Factura", "Tipo", "Concepto", "Fecha Venta", "Fecha Cobro", "Monto", "Medio Pago", "Prioridad", "Estado", "Nota"]
    filas = [
        [
            r.cliente.nombre, r.cliente.nit,
            r.factura.numero if r.factura_id else "",
            r.get_tipo_display(), r.titulo,
            r.fecha_venta.isoformat() if r.fecha_venta else "",
            r.fecha_cobro.isoformat(), r.monto,
            r.get_medio_pago_display(), r.get_prioridad_display(),
            r.situacion_label, r.nota,
        ]
        for r in RecordatorioFacturacion.objects.select_related("cliente", "factura")
    ]
    return "Recordatorios", enc, filas


DATASETS = {
    "productos": (_dataset_productos, ("inventario_ver", "inventario_gestion"), "Inventario"),
    "categorias": (_dataset_categorias, ("inventario_gestion",), "Categorías"),
    "kardex": (_dataset_kardex, ("inventario_gestion",), "Kardex / Movimientos"),
    "clientes": (_dataset_clientes, ("clientes",), "Empresas clientes"),
    "despachos": (_dataset_despachos, ("calendario", "agendar_venta"), "Agenda y despachos"),
    "facturas": (_dataset_facturas, ("facturacion",), "Facturación"),
    "recordatorios": (_dataset_recordatorios, ("facturacion",), "Recordatorios de cobro"),
}


def _responder_excel(nombre_archivo, hojas):
    wb = Workbook()
    # Reutilizamos la primera hoja por defecto
    ws0 = wb.active
    for idx, (titulo, enc, filas) in enumerate(hojas):
        ws = ws0 if idx == 0 else wb.create_sheet()
        ws.title = titulo[:31]
        _escribir_hoja(ws, enc, filas)
    bio = io.BytesIO()
    wb.save(bio)
    resp = HttpResponse(
        bio.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    resp["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
    return resp


def _responder_csv(nombre_archivo, enc, filas):
    resp = HttpResponse(_csv_bytes(enc, filas), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
    return resp


@login_required
@rol_requerido("administrador")
def centro_respaldos(request):
    from apps.facturacion.models import RecordatorioFacturacion
    modulos_info = [
        {"clave": "productos", "nombre": "Inventario de productos", "total": Producto.objects.filter(activo=True).count()},
        {"clave": "categorias", "nombre": "Categorías (Alimentos / Mascotas)", "total": Categoria.objects.count()},
        {"clave": "kardex", "nombre": "Kardex / Movimientos", "total": MovimientoInventario.objects.count()},
        {"clave": "clientes", "nombre": "Empresas clientes", "total": EmpresaCliente.objects.count()},
        {"clave": "despachos", "nombre": "Despachos y agenda", "total": DespachoVenta.objects.count()},
        {"clave": "facturas", "nombre": "Facturas y cobros", "total": Factura.objects.count()},
        {"clave": "recordatorios", "nombre": "Recordatorios de cobro y venta", "total": RecordatorioFacturacion.objects.count()},
    ]
    return render(
        request,
        "usuarios/respaldos.html",
        {
            "pagina": "respaldos",
            "modulos_info": modulos_info,
            "total_usuarios": Usuario.objects.count(),
            "hoy": timezone.localdate(),
        },
    )


@login_required
@rol_requerido("administrador")
def respaldo_completo_excel(request):
    fecha = timezone.localdate().isoformat()
    hojas = [
        _dataset_productos(),
        _dataset_categorias(),
        _dataset_kardex(),
        _dataset_clientes(),
        _dataset_despachos(),
        _dataset_facturas(),
        _dataset_recordatorios(),
        _dataset_usuarios(),
    ]
    return _responder_excel(f"nutri-bolt-respaldo-{fecha}.xlsx", hojas)


@login_required
@rol_requerido("administrador")
def respaldo_completo_csv_zip(request):
    fecha = timezone.localdate().isoformat()
    archivos = [
        ("01_productos.csv", _dataset_productos()),
        ("02_categorias.csv", _dataset_categorias()),
        ("03_kardex.csv", _dataset_kardex()),
        ("04_empresas_clientes.csv", _dataset_clientes()),
        ("05_despachos_agenda.csv", _dataset_despachos()),
        ("06_facturas.csv", _dataset_facturas()),
        ("07_recordatorios_cobro.csv", _dataset_recordatorios()),
        ("08_usuarios_roles.csv", _dataset_usuarios()),
    ]
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, (_titulo, enc, filas) in archivos:
            zf.writestr(fname, _csv_bytes(enc, filas))
    resp = HttpResponse(bio.getvalue(), content_type="application/zip")
    resp["Content-Disposition"] = f'attachment; filename="nutri-bolt-respaldo-csv-{fecha}.zip"'
    return resp


@login_required
def exportar_modulo(request, modulo, formato):
    if modulo not in DATASETS or formato not in ("csv", "excel"):
        raise Http404("Exportación no disponible")
    builder, permisos, _etiqueta = DATASETS[modulo]
    if not request.user.tiene_modulo(*permisos):
        return modulo_requerido(*permisos)(lambda _r: None)(request)
    titulo, enc, filas = builder()
    fecha = timezone.localdate().isoformat()
    if formato == "excel":
        return _responder_excel(f"nutri-bolt-{modulo}-{fecha}.xlsx", [(titulo, enc, filas)])
    return _responder_csv(f"nutri-bolt-{modulo}-{fecha}.csv", enc, filas)
