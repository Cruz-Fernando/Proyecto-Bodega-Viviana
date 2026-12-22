from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Rol, Usuario
from .modulos import CHOICES_MODULOS


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Usuario",
        widget=forms.TextInput(attrs={"placeholder": "Ej. admin o vendedor", "autofocus": True}),
    )
    password = forms.CharField(
        label="Contraseña",
        widget=forms.PasswordInput(attrs={"placeholder": "Tu contraseña"}),
    )


class UsuarioCrearForm(forms.ModelForm):
    password = forms.CharField(
        label="Contraseña inicial",
        min_length=6,
        widget=forms.PasswordInput(attrs={"placeholder": "Mínimo 6 caracteres"}),
    )
    password_confirm = forms.CharField(
        label="Confirmar contraseña",
        widget=forms.PasswordInput(attrs={"placeholder": "Repite la contraseña"}),
    )

    class Meta:
        model = Usuario
        fields = ["username", "nombre_completo", "email", "telefono", "id_rol", "estado"]
        widgets = {
            "username": forms.TextInput(attrs={"placeholder": "Ej. maria.gomez"}),
            "nombre_completo": forms.TextInput(attrs={"placeholder": "Nombre y apellido"}),
            "email": forms.EmailInput(attrs={"placeholder": "correo@bodega.local"}),
            "telefono": forms.TextInput(attrs={"placeholder": "+57 300 000 0000"}),
        }

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password")
        p2 = cleaned.get("password_confirm")
        if p1 and p2 and p1 != p2:
            self.add_error("password_confirm", "Las contraseñas no coinciden.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class UsuarioEditarForm(forms.ModelForm):
    nueva_password = forms.CharField(
        label="Nueva contraseña (opcional)",
        required=False,
        min_length=6,
        widget=forms.PasswordInput(attrs={"placeholder": "Déjalo vacío para mantenerla"}),
    )

    class Meta:
        model = Usuario
        fields = ["nombre_completo", "email", "telefono", "id_rol", "estado"]

    def save(self, commit=True):
        user = super().save(commit=False)
        nueva = self.cleaned_data.get("nueva_password")
        if nueva:
            user.set_password(nueva)
        if commit:
            user.save()
        return user


class RolForm(forms.ModelForm):
    modulos = forms.MultipleChoiceField(
        label="Módulos habilitados",
        choices=CHOICES_MODULOS,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Rol
        fields = ["nombre_rol", "descripcion", "modulos"]
        widgets = {
            "nombre_rol": forms.TextInput(attrs={"placeholder": "Ej. Vendedor, Supervisor, Bodeguero"}),
            "descripcion": forms.TextInput(attrs={"placeholder": "Breve descripción de responsabilidades"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["modulos"].initial = list(self.instance.modulos_activos)
            if self.instance.es_administrador:
                self.fields["nombre_rol"].disabled = True
                self.fields["modulos"].disabled = True

    def clean_modulos(self):
        if self.instance and self.instance.pk and self.instance.es_administrador:
            return list(self.instance.modulos_activos)
        return self.cleaned_data.get("modulos") or []
