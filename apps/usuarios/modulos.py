"""
Catálogo de módulos configurables por rol para bodega.

El rol «administrador» (y superusuarios) siempre tienen acceso a todos los
módulos, incluida la gestión de usuarios y roles. El administrador puede
editar los permisos del rol «vendedor» o crear nuevos roles personalizados.
"""

from typing import NamedTuple


class Modulo(NamedTuple):
    clave: str
    nombre: str
    grupo: str
    descripcion: str


MODULOS = (
    Modulo(
        "clientes",
        "Empresas clientes",
        "Operación comercial",
        "Registrar y consultar supermercados, franquicias, tiendas y veterinarias.",
    ),
    Modulo(
        "calendario",
        "Calendario de despachos",
        "Agenda y ventas",
        "Ver la agenda diaria, semanal y mensual de entregas y visitas de venta.",
    ),
    Modulo(
        "agendar_venta",
        "Agendar venta / entrega",
        "Agenda y ventas",
        "Programar días de venta o despacho a clientes, completar entregas y reprogramar.",
    ),
    Modulo(
        "facturacion",
        "Facturación y cobros",
        "Agenda y ventas",
        "Ver facturas emitidas, marcar pagos y descargar/imprimir comprobantes.",
    ),
    Modulo(
        "inventario_ver",
        "Consultar inventario",
        "Bodega e inventario",
        "Ver stock disponible, precios, alertas y líneas Alimentos / Mascotas.",
    ),
    Modulo(
        "inventario_gestion",
        "Gestionar inventario y kardex",
        "Bodega e inventario",
        "Crear/editar productos, categorías y registrar entradas, salidas y ajustes.",
    ),
    Modulo(
        "reportes",
        "Reportes y balances",
        "Administración",
        "Ver métricas por vendedor, empresa cliente, facturación y exportación CSV.",
    ),
)

MODULO_POR_CLAVE = {m.clave: m for m in MODULOS}
TODAS_LAS_CLAVES = tuple(m.clave for m in MODULOS)
CHOICES_MODULOS = [(m.clave, m.nombre) for m in MODULOS]


def modulos_agrupados():
    grupos = []
    por_grupo = {}
    for modulo in MODULOS:
        if modulo.grupo not in por_grupo:
            por_grupo[modulo.grupo] = []
            grupos.append((modulo.grupo, por_grupo[modulo.grupo]))
        por_grupo[modulo.grupo].append(modulo)
    return grupos


MODULOS_POR_DEFECTO = {
    "administrador": list(TODAS_LAS_CLAVES),
    "vendedor": [
        "clientes",
        "calendario",
        "agendar_venta",
        "facturacion",
        "inventario_ver",
    ],
}


def normalizar_modulos(claves):
    if not claves:
        return []
    permitidas = set(claves)
    return [c for c in TODAS_LAS_CLAVES if c in permitidas]


def modulos_por_defecto_para(nombre_rol):
    clave = (nombre_rol or "").strip().lower()
    if clave in MODULOS_POR_DEFECTO:
        return list(MODULOS_POR_DEFECTO[clave])
    return ["calendario", "inventario_ver"]
