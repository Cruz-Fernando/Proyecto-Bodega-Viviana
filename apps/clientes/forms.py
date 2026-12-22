from django import forms
from .models import EmpresaCliente


class EmpresaClienteForm(forms.ModelForm):
    class Meta:
        model = EmpresaCliente
        fields = [
            "nombre",
            "tipo",
            "nit",
            "contacto",
            "telefono",
            "correo",
            "direccion",
            "ciudad",
            "notas",
            "activo",
        ]
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Ej. Supermercado El Ahorro"}),
            "nit": forms.TextInput(attrs={"placeholder": "Ej. 900.123.456-7"}),
            "contacto": forms.TextInput(attrs={"placeholder": "Nombre del comprador / encargado"}),
            "telefono": forms.TextInput(attrs={"placeholder": "+57 300 000 0000"}),
            "correo": forms.EmailInput(attrs={"placeholder": "compras@empresa.com"}),
            "direccion": forms.TextInput(attrs={"placeholder": "Ej. Av. Principal # 10-20, bodega trasera"}),
            "ciudad": forms.TextInput(attrs={"placeholder": "Ej. Cúcuta"}),
            "notas": forms.Textarea(attrs={"rows": 2, "placeholder": "Horarios de entrega, condiciones de crédito..."}),
        }
