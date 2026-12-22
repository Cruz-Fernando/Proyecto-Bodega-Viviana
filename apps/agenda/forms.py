from django import forms
from django.utils import timezone

from apps.clientes.models import EmpresaCliente
from apps.usuarios.models import Usuario
from apps.usuarios.permissions import filtro_vendedores
from config.marca import MEDIOS_PAGO

from .models import DespachoVenta, Factura


class DespachoForm(forms.ModelForm):
    medio_pago = forms.ChoiceField(
        label="Medio de pago de la factura",
        choices=MEDIOS_PAGO,
        initial="TRANSFERENCIA",
    )
    estado_factura = forms.ChoiceField(
        label="Estado inicial de facturación",
        choices=[("pendiente", "Pendiente"), ("emitida", "Emitida"), ("pagada", "Pagada")],
        initial="emitida",
    )

    class Meta:
        model = DespachoVenta
        fields = [
            "cliente",
            "vendedor",
            "tipo",
            "fecha",
            "hora_inicio",
            "hora_fin",
            "direccion_entrega",
            "observaciones",
        ]
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "hora_inicio": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "hora_fin": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "direccion_entrega": forms.TextInput(attrs={"placeholder": "Se llena con la dirección del cliente si lo dejas vacío"}),
            "observaciones": forms.Textarea(attrs={"rows": 2, "placeholder": "Instrucciones de recepción, muelle, contacto en tienda..."}),
        }

    def __init__(self, *args, **kwargs):
        usuario_actual = kwargs.pop("usuario_actual", None)
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = EmpresaCliente.objects.filter(activo=True).order_by("nombre")
        self.fields["vendedor"].queryset = Usuario.objects.filter(filtro_vendedores()).order_by("nombre_completo")
        if not self.instance.pk:
            self.fields["fecha"].initial = self.initial.get("fecha") or timezone.localdate()
            self.fields["hora_inicio"].initial = self.initial.get("hora_inicio") or "09:00"
            self.fields["hora_fin"].initial = self.initial.get("hora_fin") or "10:00"
            if usuario_actual and not usuario_actual.es_administrador:
                self.fields["vendedor"].initial = usuario_actual


class FacturaEditarForm(forms.ModelForm):
    class Meta:
        model = Factura
        fields = ["numero", "fecha_entrega", "medio_pago", "estado", "notas"]
        widgets = {
            "fecha_entrega": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notas": forms.TextInput(attrs={"placeholder": "Ej. Transferencia #8451, crédito aprobado..."}),
        }
