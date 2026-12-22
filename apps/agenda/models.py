from datetime import datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.clientes.models import EmpresaCliente
from apps.inventario.models import Producto
from apps.usuarios.permissions import filtro_vendedores
from config.marca import MEDIOS_PAGO

DURACION_DEFECTO_MIN = 60


def _minutos(hora):
    return hora.hour * 60 + hora.minute


def hora_fin_por_defecto(hora_inicio):
    inicio = datetime.combine(datetime.min.date(), hora_inicio)
    fin = inicio + timedelta(minutes=DURACION_DEFECTO_MIN)
    if fin.date() != inicio.date():
        return inicio.replace(hour=23, minute=59).time()
    return fin.time()


class DespachoVenta(models.Model):
    """
    Equivalente a «Cita» de Prados Pets, adaptado a bodega:
    día y horario agendado para vender o entregar productos a un supermercado,
    franquicia, minimarket, veterinaria o restaurante.
    """

    TIPO_CHOICES = [
        ("venta_entrega", "Venta y entrega"),
        ("reposicion", "Reposición periódica"),
        ("preventa", "Visita / preventa"),
        ("franquicia", "Pedido franquicia / cadena"),
    ]

    ESTADO_CHOICES = [
        ("programada", "Programada"),
        ("completada", "Entregada / Completada"),
        ("cancelada", "Cancelada"),
    ]

    cliente = models.ForeignKey(
        EmpresaCliente,
        on_delete=models.PROTECT,
        related_name="despachos",
        verbose_name="Empresa cliente",
    )
    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="despachos_asignados",
        limit_choices_to=filtro_vendedores,
        verbose_name="Vendedor / Responsable",
    )
    tipo = models.CharField(
        max_length=25,
        choices=TIPO_CHOICES,
        default="venta_entrega",
        verbose_name="Tipo de visita / despacho",
    )
    fecha = models.DateField(verbose_name="Fecha de venta / entrega")
    hora_inicio = models.TimeField(verbose_name="Hora inicio")
    hora_fin = models.TimeField(blank=True, verbose_name="Hora fin")
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default="programada", verbose_name="Estado")
    direccion_entrega = models.CharField(max_length=220, blank=True, verbose_name="Dirección / sede de entrega")
    observaciones = models.TextField(blank=True, verbose_name="Observaciones")
    motivo_cancelacion = models.CharField(max_length=255, blank=True)
    stock_descontado = models.BooleanField(default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Despacho / venta agendada"
        verbose_name_plural = "Despachos y ventas agendadas"
        ordering = ["fecha", "hora_inicio"]

    def __str__(self):
        return f"{self.cliente.nombre} · {self.fecha} {self.hora_inicio.strftime('%H:%M')}"

    @property
    def total_items(self):
        return sum((item.subtotal for item in self.items.all()), Decimal("0.00"))

    @property
    def esta_atrasada(self):
        return self.estado == "programada" and self.fecha < timezone.localdate()

    @property
    def factura_principal(self):
        return self.facturas.order_by("-pk").first()

    def completar_hora_fin(self):
        if self.hora_inicio and not self.hora_fin:
            self.hora_fin = hora_fin_por_defecto(self.hora_inicio)

    def clean(self):
        self.completar_hora_fin()
        if self.hora_inicio and self.hora_fin and self.hora_fin <= self.hora_inicio:
            raise ValidationError({"hora_fin": "La hora de fin debe ser posterior a la hora de inicio."})

        # Validación de cruce de horario para el mismo vendedor (similar a Prados Pets)
        if self.vendedor_id and self.fecha and self.hora_inicio and self.hora_fin and self.estado != "cancelada":
            ini_n, fin_n = _minutos(self.hora_inicio), _minutos(self.hora_fin)
            conflictos = DespachoVenta.objects.filter(
                vendedor_id=self.vendedor_id,
                fecha=self.fecha,
            ).exclude(estado="cancelada")
            if self.pk:
                conflictos = conflictos.exclude(pk=self.pk)
            for otro in conflictos:
                ini_o, fin_o = _minutos(otro.hora_inicio), _minutos(otro.hora_fin)
                if ini_n < fin_o and fin_n > ini_o:
                    raise ValidationError(
                        f"{self.vendedor} ya tiene agendada una entrega con {otro.cliente.nombre} "
                        f"de {otro.hora_inicio.strftime('%H:%M')} a {otro.hora_fin.strftime('%H:%M')}."
                    )

    def save(self, *args, **kwargs):
        self.completar_hora_fin()
        if not self.direccion_entrega and self.cliente_id:
            self.direccion_entrega = self.cliente.direccion
        super().save(*args, **kwargs)


class ItemDespacho(models.Model):
    """Línea de producto dentro de una venta / entrega agendada."""

    despacho = models.ForeignKey(
        DespachoVenta,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Despacho",
    )
    producto = models.ForeignKey(
        Producto,
        on_delete=models.PROTECT,
        related_name="items_despacho",
        verbose_name="Producto",
    )
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)], verbose_name="Cantidad")
    precio_unitario = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        verbose_name="Precio unitario ($)",
    )
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        verbose_name = "Producto del despacho"
        verbose_name_plural = "Productos del despacho"

    def save(self, *args, **kwargs):
        self.subtotal = Decimal(self.cantidad) * Decimal(self.precio_unitario)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.cantidad} × {self.producto.nombre}"


class Factura(models.Model):
    ESTADO_CHOICES = [
        ("pendiente", "Pendiente"),
        ("emitida", "Emitida"),
        ("pagada", "Pagada"),
        ("anulada", "Anulada"),
    ]

    numero = models.CharField(max_length=30, unique=True, verbose_name="N.º de factura")
    despacho = models.ForeignKey(
        DespachoVenta,
        on_delete=models.CASCADE,
        related_name="facturas",
        verbose_name="Despacho / venta",
    )
    cliente = models.ForeignKey(
        EmpresaCliente,
        on_delete=models.PROTECT,
        related_name="facturas",
        verbose_name="Empresa cliente",
    )
    fecha_emision = models.DateField(default=timezone.localdate, verbose_name="Fecha emisión")
    fecha_entrega = models.DateField(verbose_name="Fecha de entrega")
    medio_pago = models.CharField(max_length=20, choices=MEDIOS_PAGO, default="TRANSFERENCIA", verbose_name="Medio de pago")
    estado = models.CharField(max_length=15, choices=ESTADO_CHOICES, default="emitida", verbose_name="Estado facturación")
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    notas = models.CharField(max_length=255, blank=True, verbose_name="Notas")

    class Meta:
        verbose_name = "Factura"
        verbose_name_plural = "Facturas"
        ordering = ["-fecha_emision", "-pk"]

    def __str__(self):
        return f"{self.numero} — {self.cliente.nombre}"

    @staticmethod
    def generar_numero():
        anio = timezone.localdate().year
        prefijo = f"FAC-{anio}-"
        existentes = Factura.objects.filter(numero__startswith=prefijo).values_list("numero", flat=True)
        max_n = 0
        for num in existentes:
            parte = num.replace(prefijo, "").strip()
            if parte.isdigit():
                max_n = max(max_n, int(parte))
        return f"{prefijo}{max_n + 1:03d}"
