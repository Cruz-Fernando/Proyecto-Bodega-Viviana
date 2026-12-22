from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Categoria(models.Model):
    LINEA_CHOICES = [
        ("alimentos", "Alimentos"),
        ("mascotas", "Mascotas"),
    ]

    nombre = models.CharField(max_length=80, unique=True, verbose_name="Nombre")
    linea = models.CharField(max_length=20, choices=LINEA_CHOICES, default="alimentos", verbose_name="Línea")
    descripcion = models.CharField(max_length=180, blank=True, verbose_name="Descripción")

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["linea", "nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.get_linea_display()})"


class Producto(models.Model):
    UNIDAD_CHOICES = [
        ("und", "Unidad (und)"),
        ("kg", "Kilogramo (kg)"),
        ("bol", "Bolsa / Bulto (bol)"),
        ("cja", "Caja (cja)"),
        ("pq", "Paquete (pq)"),
        ("lt", "Litro (lt)"),
        ("lat", "Lata (lat)"),
        ("bot", "Botella (bot)"),
    ]

    sku = models.CharField(max_length=30, unique=True, verbose_name="SKU / Código")
    nombre = models.CharField(max_length=140, verbose_name="Producto")
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="productos",
        verbose_name="Categoría",
    )
    stock = models.PositiveIntegerField(default=0, verbose_name="Stock actual")
    stock_minimo = models.PositiveIntegerField(default=5, verbose_name="Stock mínimo (alerta)")
    precio_venta = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        verbose_name="Precio mayorista ($)",
    )
    unidad = models.CharField(max_length=10, choices=UNIDAD_CHOICES, default="und", verbose_name="Unidad")
    proveedor = models.CharField(max_length=120, blank=True, verbose_name="Proveedor")
    ubicacion = models.CharField(max_length=80, blank=True, verbose_name="Ubicación / Pasillo")
    activo = models.BooleanField(default=True, verbose_name="Activo")
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} [{self.sku}]"

    @property
    def valor_total(self):
        return self.stock * self.precio_venta

    @property
    def estado_stock(self):
        if self.stock <= 0:
            return "agotado"
        if self.stock <= self.stock_minimo:
            return "bajo"
        return "ok"

    @property
    def estado_label(self):
        return {"agotado": "Agotado", "bajo": "Stock bajo", "ok": "En stock"}[self.estado_stock]

    @property
    def stock_pct(self):
        meta = max(self.stock_minimo * 2, 10)
        return min(100, round((self.stock / meta) * 100))


class MovimientoInventario(models.Model):
    TIPO_CHOICES = [
        ("ENTRADA", "Entrada (+)"),
        ("SALIDA", "Salida (-)"),
        ("AJUSTE", "Ajuste (=)"),
    ]

    producto = models.ForeignKey(
        Producto,
        on_delete=models.CASCADE,
        related_name="movimientos",
        verbose_name="Producto",
    )
    tipo = models.CharField(max_length=15, choices=TIPO_CHOICES, verbose_name="Tipo")
    cantidad = models.PositiveIntegerField(verbose_name="Cantidad")
    stock_anterior = models.PositiveIntegerField(default=0)
    stock_nuevo = models.PositiveIntegerField(default=0)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Responsable",
    )
    observacion = models.CharField(max_length=255, blank=True, verbose_name="Motivo / Nota")
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Movimiento de inventario"
        verbose_name_plural = "Movimientos de inventario"
        ordering = ["-fecha", "-pk"]

    def __str__(self):
        return f"{self.tipo} · {self.producto.sku} ({self.cantidad})"
