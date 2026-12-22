from functools import wraps

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import redirect, render


def _normalizar(nombre):
    return (nombre or "").strip().lower()


def obtener_rol(usuario):
    if not getattr(usuario, "is_authenticated", False):
        return ""
    rol = getattr(usuario, "id_rol", None)
    return _normalizar(rol.nombre_rol) if rol else ""


def tiene_rol(usuario, *roles_permitidos):
    if not getattr(usuario, "is_authenticated", False):
        return False
    if usuario.is_superuser:
        return True
    permitidos = {_normalizar(r) for r in roles_permitidos}
    return obtener_rol(usuario) in permitidos


def tiene_modulo(usuario, *modulos_permitidos):
    if not getattr(usuario, "is_authenticated", False):
        return False
    if usuario.is_superuser or getattr(usuario, "es_administrador", False):
        return True
    rol = getattr(usuario, "id_rol", None)
    if rol is None:
        return False
    activos = rol.modulos_activos
    return any(m in activos for m in modulos_permitidos)


def rol_requerido(*roles_permitidos):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("usuarios:login")
            if tiene_rol(request.user, *roles_permitidos):
                return view_func(request, *args, **kwargs)
            messages.error(request, "No tienes permisos suficientes para esta sección.")
            return render(request, "403.html", status=403)
        return _wrapped
    return decorator


def modulo_requerido(*modulos_permitidos):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("usuarios:login")
            if tiene_modulo(request.user, *modulos_permitidos):
                return view_func(request, *args, **kwargs)
            messages.error(request, "Tu rol no tiene habilitado acceso a este módulo.")
            return render(request, "403.html", status=403)
        return _wrapped
    return decorator


def filtro_vendedores():
    """Usuarios activos que pueden ser responsables de ventas/entregas."""
    return Q(estado="activo") & (
        Q(id_rol__nombre_rol__iexact="vendedor")
        | Q(id_rol__nombre_rol__iexact="administrador")
        | Q(is_superuser=True)
    )
