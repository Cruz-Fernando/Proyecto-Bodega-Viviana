import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.usuarios.permissions import modulo_requerido

from .forms import CategoriaForm, MovimientoForm, ProductoForm
from .models import Categoria, MovimientoInventario, Producto


@login_required
@modulo_requerido("inventario_ver", "inventario_gestion")
def lista_productos(request):
    linea = (request.GET.get("linea") or "").strip()
    categoria_id = (request.GET.get("categoria") or "").strip()
    estado = (request.GET.get("estado") or "").strip()
    q = (request.GET.get("q") or "").strip()

    productos = Producto.objects.select_related("categoria").filter(activo=True)
    if linea in ("alimentos", "mascotas"):
        productos = productos.filter(categoria__linea=linea)
    if categoria_id.isdigit():
        productos = productos.filter(categoria_id=int(categoria_id))
    if estado == "alertas":
        productos = productos.filter(stock__lte=F("stock_minimo"))
    elif estado == "bajo":
        productos = productos.filter(stock__gt=0, stock__lte=F("stock_minimo"))
    elif estado == "agotado":
        productos = productos.filter(stock=0)
    elif estado == "ok":
        productos = productos.filter(stock__gt=F("stock_minimo"))
    if q:
        productos = productos.filter(
            Q(nombre__icontains=q)
            | Q(sku__icontains=q)
            | Q(proveedor__icontains=q)
            | Q(ubicacion__icontains=q)
        )

    categorias = Categoria.objects.all()
    return render(
        request,
        "inventario/productos_lista.html",
        {
            "pagina": "inventario",
            "productos": productos,
            "categorias": categorias,
            "linea_sel": linea,
            "categoria_sel": categoria_id,
            "estado_sel": estado,
            "q": q,
            "puede_gestionar": request.user.tiene_modulo("inventario_gestion"),
        },
    )


@login_required
@modulo_requerido("inventario_gestion")
def producto_nuevo(request):
    form = ProductoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            prod = form.save()
            if prod.stock > 0:
                MovimientoInventario.objects.create(
                    producto=prod,
                    tipo="ENTRADA",
                    cantidad=prod.stock,
                    stock_anterior=0,
                    stock_nuevo=prod.stock,
                    usuario=request.user,
                    observacion="Stock inicial al registrar producto",
                )
        messages.success(request, f"Producto «{prod.nombre}» registrado.")
        return redirect("inventario:productos")
    return render(
        request,
        "inventario/producto_form.html",
        {"pagina": "inventario", "form": form, "titulo": "Nuevo producto"},
    )


@login_required
@modulo_requerido("inventario_gestion")
def producto_editar(request, pk):
    prod = get_object_or_404(Producto, pk=pk)
    stock_previo = prod.stock
    form = ProductoForm(request.POST or None, instance=prod)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            prod = form.save()
            if prod.stock != stock_previo:
                MovimientoInventario.objects.create(
                    producto=prod,
                    tipo="AJUSTE",
                    cantidad=prod.stock,
                    stock_anterior=stock_previo,
                    stock_nuevo=prod.stock,
                    usuario=request.user,
                    observacion="Ajuste al editar producto",
                )
        messages.success(request, f"Producto «{prod.nombre}» actualizado.")
        return redirect("inventario:productos")
    return render(
        request,
        "inventario/producto_form.html",
        {"pagina": "inventario", "form": form, "titulo": f"Editar: {prod.nombre}", "producto": prod},
    )


@login_required
@modulo_requerido("inventario_gestion")
def lista_movimientos(request):
    tipo = (request.GET.get("tipo") or "").strip()
    q = (request.GET.get("q") or "").strip()

    movimientos = MovimientoInventario.objects.select_related("producto", "usuario")
    if tipo in ("ENTRADA", "SALIDA", "AJUSTE"):
        movimientos = movimientos.filter(tipo=tipo)
    if q:
        movimientos = movimientos.filter(
            Q(producto__nombre__icontains=q)
            | Q(producto__sku__icontains=q)
            | Q(observacion__icontains=q)
        )

    return render(
        request,
        "inventario/movimientos_lista.html",
        {"pagina": "movimientos", "movimientos": movimientos[:150], "tipo_sel": tipo, "q": q},
    )


@login_required
@modulo_requerido("inventario_gestion")
def movimiento_nuevo(request):
    initial = {}
    prod_id = request.GET.get("producto")
    if prod_id and prod_id.isdigit():
        initial["producto"] = int(prod_id)
    if request.GET.get("tipo") in ("ENTRADA", "SALIDA", "AJUSTE"):
        initial["tipo"] = request.GET.get("tipo")

    form = MovimientoForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        mov = form.save(commit=False)
        with transaction.atomic():
            prod = Producto.objects.select_for_update().get(pk=mov.producto_id)
            prev = prod.stock
            if mov.tipo == "ENTRADA":
                if mov.cantidad <= 0:
                    messages.error(request, "La cantidad de entrada debe ser mayor que 0.")
                    return render(request, "inventario/movimiento_form.html", {"pagina": "movimientos", "form": form})
                nuevo = prev + mov.cantidad
            elif mov.tipo == "SALIDA":
                if mov.cantidad <= 0:
                    messages.error(request, "La cantidad de salida debe ser mayor que 0.")
                    return render(request, "inventario/movimiento_form.html", {"pagina": "movimientos", "form": form})
                if mov.cantidad > prev:
                    messages.error(request, f"Stock insuficiente. Disponible: {prev} {prod.unidad}.")
                    return render(request, "inventario/movimiento_form.html", {"pagina": "movimientos", "form": form})
                nuevo = prev - mov.cantidad
            else:
                nuevo = mov.cantidad

            prod.stock = nuevo
            prod.save(update_fields=["stock", "actualizado"])
            mov.stock_anterior = prev
            mov.stock_nuevo = nuevo
            mov.usuario = request.user
            mov.save()
        messages.success(request, f"Movimiento aplicado a «{prod.nombre}» ({prev} → {nuevo} {prod.unidad}).")
        return redirect("inventario:movimientos")

    return render(request, "inventario/movimiento_form.html", {"pagina": "movimientos", "form": form})


@login_required
@modulo_requerido("inventario_gestion")
def lista_categorias(request):
    form = CategoriaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cat = form.save()
        messages.success(request, f"Categoría «{cat.nombre}» agregada.")
        return redirect("inventario:categorias")

    categorias = Categoria.objects.annotate(
        total_skus=Count("productos", filter=Q(productos__activo=True)),
        total_unidades=Sum("productos__stock", filter=Q(productos__activo=True)),
    )
    return render(
        request,
        "inventario/categorias_lista.html",
        {"pagina": "categorias", "categorias": categorias, "form": form},
    )


@login_required
@modulo_requerido("inventario_ver", "inventario_gestion")
def exportar_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="nutri-bolt-inventario.csv"'
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["SKU", "Línea", "Producto", "Categoría", "Stock", "Stock Mín.", "Unidad", "Precio Mayorista", "Valor Total", "Proveedor", "Ubicación", "Estado"])
    for p in Producto.objects.select_related("categoria").filter(activo=True):
        writer.writerow([
            p.sku,
            p.categoria.get_linea_display(),
            p.nombre,
            p.categoria.nombre,
            p.stock,
            p.stock_minimo,
            p.unidad,
            f"{p.precio_venta:.2f}",
            f"{p.valor_total:.2f}",
            p.proveedor,
            p.ubicacion,
            p.estado_label,
        ])
    return response
