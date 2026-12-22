from django import forms
from .models import Categoria, MovimientoInventario, Producto


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ["nombre", "linea", "descripcion"]
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Ej. Alimento mascotas"}),
            "descripcion": forms.TextInput(attrs={"placeholder": "Breve descripción (opcional)"}),
        }


class ProductoForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = [
            "sku",
            "nombre",
            "categoria",
            "stock",
            "stock_minimo",
            "precio_venta",
            "unidad",
            "proveedor",
            "ubicacion",
            "activo",
        ]
        widgets = {
            "sku": forms.TextInput(attrs={"placeholder": "Ej. MAS-010 o ALI-010"}),
            "nombre": forms.TextInput(attrs={"placeholder": "Ej. Croquetas Perro Adulto 15 kg"}),
            "proveedor": forms.TextInput(attrs={"placeholder": "Ej. PetNutri Distribuidora"}),
            "ubicacion": forms.TextInput(attrs={"placeholder": "Ej. Zona Mascotas · Pasillo 2"}),
        }


class MovimientoForm(forms.ModelForm):
    class Meta:
        model = MovimientoInventario
        fields = ["producto", "tipo", "cantidad", "observacion"]
        widgets = {
            "observacion": forms.TextInput(attrs={"placeholder": "Ej. Compra proveedor, conteo físico, devolución..."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["producto"].queryset = Producto.objects.filter(activo=True).order_by("nombre")
