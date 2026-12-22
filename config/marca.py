"""Identidad de marca de bodega (Alimentos y Productos para Mascotas)."""

import os

MEDIOS_PAGO = [
    ("TRANSFERENCIA", "Transferencia"),
    ("NEQUI", "Nequi"),
    ("EFECTIVO", "Efectivo"),
    ("CREDITO_15", "Crédito 15 días"),
    ("CREDITO_30", "Crédito 30 días"),
]

COLORES = {
    "primario": "#166534",      # verde fresco bodega / alimentos
    "primario_oscuro": "#14532D",
    "mascota": "#C2410C",       # terracota / mascotas
    "suave": "#EBF5EE",
    "borde": "#D6E2D8",
    "texto": "#161D17",
    "gris": "#5C6B5E",
}

BODEGA = {
    "nombre": os.environ.get("BODEGA_NOMBRE", "bodega"),
    "eslogan": os.environ.get("BODEGA_ESLOGAN", "Alimentos y Productos para Mascotas"),
    "ciudad": os.environ.get("BODEGA_CIUDAD", "Cúcuta, Colombia"),
    "direccion": os.environ.get("BODEGA_DIRECCION", "Zona Industrial · Bodega 4"),
    "telefono": os.environ.get("BODEGA_TELEFONO", "+57 300 000 0000"),
    "correo": os.environ.get("BODEGA_CORREO", "ventas@bodega.local"),
    "medios_pago": os.environ.get("BODEGA_MEDIOS_PAGO", "Transferencia, Nequi, Efectivo y Crédito"),
}


def contexto_marca(request=None):
    return {"marca": COLORES, "bodega": BODEGA}
