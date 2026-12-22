import re
from decimal import Decimal
from urllib.parse import quote

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.agenda.models import Factura
from apps.clientes.models import EmpresaCliente
from config.marca import MEDIOS_PAGO


class RecordatorioFacturacion(models.Model):
    """
    Recordatorios de fechas de cobro, fechas de venta y seguimiento de facturas
    por empresa cliente en Nutri Bolt.
    """

    TIPO_CHOICES = [
        ("cobro", "Fecha de cobro"),
        ("venta", "Fecha de venta"),
        ("seguimiento", "Seguimiento de factura"),
    ]

    ESTADO_CHOICES = [
        ("pendiente", "Pendiente"),
        ("avisado", "Avisado"),
        ("cobrado", "Cobrado / Completado"),
        ("cancelado", "Cancelado"),
    ]

    PRIORIDAD_CHOICES = [
        ("alta", "Alta"),
        ("media", "Media"),
        ("baja", "Baja"),
    ]

    cliente = models.ForeignKey(
        EmpresaCliente,
        on_delete=models.CASCADE,
        related_name="recordatorios_facturacion",
        verbose_name="Empresa cliente",
    )
    factura = models.ForeignKey(
        Factura,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recordatorios",
        verbose_name="Factura asociada (opcional)",
    )
    tipo = models.CharField(
        max_length=20,
        choices=TIPO_CHOICES,
        default="cobro",
        verbose_name="Tipo de recordatorio",
    )
    titulo = models.CharField(
        max_length=160,
        verbose_name="Título / Concepto",
    )
    fecha_venta = models.DateField(
        null=True,
        blank=True,
        verbose_name="Fecha de venta",
    )
    fecha_cobro = models.DateField(
        verbose_name="Fecha de cobro / aviso",
    )
    monto = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        verbose_name="Monto ($)",
    )
    medio_pago = models.CharField(
        max_length=20,
        choices=MEDIOS_PAGO,
        default="TRANSFERENCIA",
        verbose_name="Medio de pago",
    )
    prioridad = models.CharField(
        max_length=10,
        choices=PRIORIDAD_CHOICES,
        default="media",
        verbose_name="Prioridad",
    )
    estado = models.CharField(
        max_length=15,
        choices=ESTADO_CHOICES,
        default="pendiente",
        verbose_name="Estado",
    )
    nota = models.TextField(
        blank=True,
        verbose_name="Notas / Detalle",
    )
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recordatorios_creados",
        verbose_name="Creado por",
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Recordatorio de facturación"
        verbose_name_plural = "Recordatorios de facturación"
        ordering = ["fecha_cobro", "-prioridad", "-pk"]

    def __str__(self):
        return f"{self.cliente.nombre} · {self.titulo} ({self.fecha_cobro})"

    @property
    def esta_activo(self):
        return self.estado in ("pendiente", "avisado")

    @property
    def esta_vencido(self):
        return self.esta_activo and self.fecha_cobro < timezone.localdate()

    @property
    def es_hoy(self):
        return self.esta_activo and self.fecha_cobro == timezone.localdate()

    @property
    def dias_restantes(self):
        return (self.fecha_cobro - timezone.localdate()).days

    @property
    def situacion(self):
        if self.estado == "cobrado":
            return "cobrado"
        if self.estado == "cancelado":
            return "cancelado"
        if self.esta_vencido:
            return "vencido"
        if self.es_hoy:
            return "hoy"
        return self.estado

    @property
    def situacion_label(self):
        return {
            "vencido": "Vencido",
            "hoy": "Vence hoy",
            "pendiente": "Pendiente",
            "avisado": "Avisado",
            "cobrado": "Cobrado",
            "cancelado": "Cancelado",
        }[self.situacion]

    @property
    def whatsapp_url(self):
        tel = re.sub(r"\D", "", self.cliente.telefono or "")
        if not tel:
            return ""
        if len(tel) == 10 and tel.startswith("3"):
            tel = f"57{tel}"
        ref_fac = f" (Factura {self.factura.numero})" if self.factura_id else ""
        monto_txt = f"${self.monto:,.0f}".replace(",", ".") if self.monto else ""
        if self.tipo == "venta":
            msg = (
                f"Hola {self.cliente.contacto or self.cliente.nombre}, "
                f"te escribimos de Nutri Bolt para confirmar la fecha de venta/pedido "
                f"«{self.titulo}» programada para el {self.fecha_cobro.strftime('%d/%m/%Y')}."
            )
        else:
            msg = (
                f"Hola {self.cliente.contacto or self.cliente.nombre}, "
                f"te recordamos cordialmente de parte de Nutri Bolt el {self.get_tipo_display().lower()} "
                f"«{self.titulo}»{ref_fac}"
                f"{f' por {monto_txt}' if monto_txt else ''} "
                f"con fecha {self.fecha_cobro.strftime('%d/%m/%Y')}. ¡Gracias!"
            )
        return f"https://wa.me/{tel}?text={quote(msg)}"
