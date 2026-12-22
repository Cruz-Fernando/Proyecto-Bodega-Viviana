from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from apps.agenda.models import DespachoVenta, Factura
from apps.clientes.models import EmpresaCliente
from apps.inventario.models import MovimientoInventario, Producto

from .forms import LoginForm, RolForm, UsuarioCrearForm, UsuarioEditarForm
from .models import Rol, Usuario
from .modulos import modulos_agrupados
from .permissions import rol_requerido


def login_view(request):
    if request.user.is_authenticated:
        return redirect("usuarios:dashboard")
    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        messages.success(request, f"Bienvenido, {form.get_user()}.")
        next_url = request.GET.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect("usuarios:dashboard")
    return render(request, "usuarios/login.html", {"form": form})


@login_required
def logout_view(request):
    logout(request)
    messages.info(request, "Sesión cerrada correctamente.")
    return redirect("usuarios:login")


@login_required
def dashboard(request):
    hoy = timezone.localdate()

    productos_activos = list(Producto.objects.filter(activo=True).select_related("categoria"))
    total_skus = len(productos_activos)
    total_unidades = sum(p.stock for p in productos_activos)
    valor_inventario = sum(p.valor_total for p in productos_activos)
    alertas_todas = sorted(
        [p for p in productos_activos if p.stock <= p.stock_minimo],
        key=lambda p: p.stock,
    )
    total_alertas = len(alertas_todas)
    alertas = alertas_todas[:6]

    # Alimentos vs Mascotas (sin consultas duplicadas)
    def _resumen_linea(linea):
        qs = [p for p in productos_activos if p.categoria.linea == linea]
        return {
            "skus": len(qs),
            "unidades": sum(p.stock for p in qs),
            "valor": sum(p.valor_total for p in qs),
            "alertas": sum(1 for p in qs if p.stock <= p.stock_minimo),
        }

    alimentos = _resumen_linea("alimentos")
    mascotas = _resumen_linea("mascotas")
    alimentos["pct"] = round((alimentos["valor"] / valor_inventario) * 100) if valor_inventario else 0
    mascotas["pct"] = max(0, 100 - alimentos["pct"]) if valor_inventario else 0

    # Agenda y facturación
    despachos_hoy = (
        DespachoVenta.objects.filter(fecha=hoy)
        .exclude(estado="cancelada")
        .select_related("cliente", "vendedor")
        .order_by("hora_inicio")
    )
    proximos_despachos = (
        DespachoVenta.objects.filter(estado="programada")
        .select_related("cliente", "vendedor")
        .prefetch_related("items", "facturas")
        .order_by("fecha", "hora_inicio")[:6]
    )
    facturas_pendientes = Factura.objects.filter(estado__in=["pendiente", "emitida"])
    por_cobrar = facturas_pendientes.aggregate(t=Sum("total"))["t"] or 0

    movimientos_recientes = MovimientoInventario.objects.select_related("producto", "usuario")[:6]

    contexto = {
        "pagina": "dashboard",
        "hoy": hoy,
        "total_skus": total_skus,
        "total_unidades": total_unidades,
        "valor_inventario": valor_inventario,
        "total_alertas": total_alertas,
        "alertas": alertas,
        "total_clientes": EmpresaCliente.objects.filter(activo=True).count(),
        "alimentos": alimentos,
        "mascotas": mascotas,
        "despachos_hoy_count": despachos_hoy.count(),
        "proximos_despachos": proximos_despachos,
        "facturas_pendientes_count": facturas_pendientes.count(),
        "por_cobrar": por_cobrar,
        "movimientos_recientes": movimientos_recientes,
    }
    return render(request, "usuarios/dashboard.html", contexto)


# --- Gestión de Usuarios (solo Administrador) ---

@login_required
@rol_requerido("administrador")
def usuarios_lista(request):
    usuarios = Usuario.objects.select_related("id_rol").all()
    roles = Rol.objects.all()
    return render(
        request,
        "usuarios/usuarios_lista.html",
        {"pagina": "usuarios", "usuarios": usuarios, "roles": roles},
    )


@login_required
@rol_requerido("administrador")
def usuario_nuevo(request):
    form = UsuarioCrearForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        u = form.save()
        messages.success(request, f"Usuario «{u.username}» creado con rol {u.id_rol}.")
        return redirect("usuarios:usuarios_lista")
    return render(
        request,
        "usuarios/usuario_form.html",
        {"pagina": "usuarios", "form": form, "titulo": "Nuevo usuario", "es_nuevo": True},
    )


@login_required
@rol_requerido("administrador")
def usuario_editar(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    form = UsuarioEditarForm(request.POST or None, instance=usuario)
    if request.method == "POST" and form.is_valid():
        if usuario == request.user and (
            form.cleaned_data.get("estado") != "activo"
            or not form.cleaned_data.get("id_rol").es_administrador
        ):
            messages.error(request, "No puedes desactivar tu propia cuenta ni quitarte el rol Administrador.")
        else:
            form.save()
            messages.success(request, f"Usuario «{usuario.username}» actualizado.")
            return redirect("usuarios:usuarios_lista")
    return render(
        request,
        "usuarios/usuario_form.html",
        {
            "pagina": "usuarios",
            "form": form,
            "titulo": f"Editar usuario: {usuario.username}",
            "es_nuevo": False,
            "usuario_obj": usuario,
        },
    )


@login_required
@rol_requerido("administrador")
def usuario_eliminar(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    if usuario == request.user:
        messages.error(request, "No puedes eliminar tu propia cuenta en sesión.")
        return redirect("usuarios:usuarios_lista")
    if request.method == "POST":
        nombre = usuario.username
        usuario.delete()
        messages.success(request, f"Usuario «{nombre}» eliminado.")
        return redirect("usuarios:usuarios_lista")
    return render(
        request,
        "usuarios/confirmar_eliminar.html",
        {
            "pagina": "usuarios",
            "titulo": "Eliminar usuario",
            "mensaje": f"¿Seguro que deseas eliminar la cuenta «{usuario.username}» ({usuario.nombre_completo})?",
            "volver_url": "usuarios:usuarios_lista",
        },
    )


# --- Gestión de Roles (solo Administrador) ---

@login_required
@rol_requerido("administrador")
def roles_lista(request):
    roles = Rol.objects.prefetch_related("usuarios").all()
    return render(request, "usuarios/roles_lista.html", {"pagina": "roles", "roles": roles})


@login_required
@rol_requerido("administrador")
def rol_nuevo(request):
    form = RolForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        rol = form.save()
        messages.success(request, f"Rol «{rol.nombre_rol}» creado.")
        return redirect("usuarios:roles_lista")
    return render(
        request,
        "usuarios/rol_form.html",
        {"pagina": "roles", "form": form, "titulo": "Nuevo rol", "grupos_modulos": modulos_agrupados()},
    )


@login_required
@rol_requerido("administrador")
def rol_editar(request, pk):
    rol = get_object_or_404(Rol, pk=pk)
    form = RolForm(request.POST or None, instance=rol)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Permisos del rol «{rol.nombre_rol}» actualizados.")
        return redirect("usuarios:roles_lista")
    return render(
        request,
        "usuarios/rol_form.html",
        {
            "pagina": "roles",
            "form": form,
            "titulo": f"Editar rol: {rol.nombre_rol}",
            "rol_obj": rol,
            "grupos_modulos": modulos_agrupados(),
        },
    )


@login_required
@rol_requerido("administrador")
def rol_eliminar(request, pk):
    rol = get_object_or_404(Rol, pk=pk)
    if rol.es_administrador:
        messages.error(request, "El rol Administrador no se puede eliminar.")
        return redirect("usuarios:roles_lista")
    if rol.usuarios.exists():
        messages.error(request, f"No puedes eliminar «{rol.nombre_rol}» porque tiene usuarios asignados.")
        return redirect("usuarios:roles_lista")
    if request.method == "POST":
        nombre = rol.nombre_rol
        rol.delete()
        messages.success(request, f"Rol «{nombre}» eliminado.")
        return redirect("usuarios:roles_lista")
    return render(
        request,
        "usuarios/confirmar_eliminar.html",
        {
            "pagina": "roles",
            "titulo": "Eliminar rol",
            "mensaje": f"¿Deseas eliminar el rol «{rol.nombre_rol}»?",
            "volver_url": "usuarios:roles_lista",
        },
    )
