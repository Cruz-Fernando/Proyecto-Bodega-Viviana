from django.db import models


class EmpresaCliente(models.Model):
    """Empresas a las que bodega vende y programa entregas (supermercados, franquicias, etc.)."""

    TIPO_CHOICES = [
        ("supermercado", "Supermercado"),
        ("franquicia", "Franquicia / Cadena"),
        ("minimarket", "Minimarket / Tienda"),
        ("veterinaria", "Veterinaria / Pet Shop"),
        ("restaurante", "Restaurante / Café"),
        ("distribuidor", "Distribuidor mayorista"),
        ("otro", "Otro"),
    ]

    nombre = models.CharField(max_length=150, unique=True, verbose_name="Nombre de la empresa")
    tipo = models.CharField(max_length=25, choices=TIPO_CHOICES, default="supermercado", verbose_name="Tipo de cliente")
    nit = models.CharField(max_length=30, blank=True, verbose_name="NIT / RUC")
    contacto = models.CharField(max_length=120, blank=True, verbose_name="Persona de contacto")
    telefono = models.CharField(max_length=30, blank=True, verbose_name="Teléfono / WhatsApp")
    correo = models.EmailField(blank=True, verbose_name="Correo electrónico")
    direccion = models.CharField(max_length=220, blank=True, verbose_name="Dirección de entrega")
    ciudad = models.CharField(max_length=80, blank=True, default="Cúcuta", verbose_name="Ciudad")
    notas = models.TextField(blank=True, verbose_name="Observaciones / horarios de recepción")
    activo = models.BooleanField(default=True, verbose_name="Activo")
    fecha_registro = models.DateField(auto_now_add=True)

    class Meta:
        verbose_name = "Empresa cliente"
        verbose_name_plural = "Empresas clientes"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"
