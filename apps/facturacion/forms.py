from django import forms
from django.utils import timezone

from apps.agenda.models import Factura
from apps.clientes.models import EmpresaCliente

from .models import RecordatorioFacturacion


class RecordatorioForm(forms.ModelForm):
    class Meta:
        model = RecordatorioFacturacion
        fields = [
            "cliente",
            "factura",
            "tipo",
            "titulo",
            "fecha_venta",
            "fecha_cobro",
            "monto",
            "medio_pago",
            "prioridad",
            "estado",
            "nota",
        ]
        widgets = {
            "titulo": forms.TextInput(attrs={"placeholder": "Ej. Cobro quincenal croquetas / Venta mensual"}),
            "fecha_venta": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "fecha_cobro": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "nota": forms.Textarea(attrs={"rows": 2, "placeholder": "Contacto de tesorería, banco, horario de llamada..."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = EmpresaCliente.objects.filter(activo=True).order_by("nombre")
        self.fields["factura"].queryset = Factura.objects.exclude(estado="anulada").select_related("cliente").order_by("-fecha_emision", "-pk")
        self.fields["factura"].required = False
        if not self.instance.pk:
            self.fields["fecha_cobro"].initial = self.initial.get("fecha_cobro") or timezone.localdate()
            self.fields["fecha_venta"].initial = self.initial.get("fecha_venta") or timezone.localdate()
