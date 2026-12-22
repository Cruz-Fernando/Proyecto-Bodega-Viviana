from django.contrib.auth.models import AbstractUser
from django.db import models

from .modulos import (
    MODULO_POR_CLAVE,
    TODAS_LAS_CLAVES,
    modulos_por_defecto_para,
    normalizar_modulos,
)


class Rol(models.Model):
    """Roles del sistema y módulos que el administrador habilita para cada uno."""

    id_rol = models.AutoField(primary_key=True)
    nombre_rol = models.CharField(max_length=50, unique=True, verbose_name="Nombre del rol")
    descripcion = models.CharField(max_length=255, blank=True, verbose_name="Descripción")
    modulos = models.JSONField(
        null=True,
        blank=True,
        default=None,
        verbose_name="Módulos habilitados",
    )

    class Meta:
        verbose_name = "Rol"
        verbose_name_plural = "Roles"
        ordering = ["nombre_rol"]

    def __str__(self):
        return self.nombre_rol

    @property
    def es_administrador(self):
        return (self.nombre_rol or "").strip().lower() == "administrador"

    @property
    def modulos_activos(self):
        if self.es_administrador:
            return frozenset(TODAS_LAS_CLAVES)
        if self.modulos is None:
            return frozenset(modulos_por_defecto_para(self.nombre_rol))
        return frozenset(self.modulos)

    @property
    def modulos_detalle(self):
        activos = self.modulos_activos
        return [MODULO_POR_CLAVE[c] for c in TODAS_LAS_CLAVES if c in activos]

    def tiene_modulo(self, clave):
        return clave in self.modulos_activos

    def save(self, *args, **kwargs):
        if self.es_administrador:
            self.modulos = list(TODAS_LAS_CLAVES)
        elif self.modulos is None:
            self.modulos = modulos_por_defecto_para(self.nombre_rol)
        else:
            self.modulos = normalizar_modulos(self.modulos)
        super().save(*args, **kwargs)


class Usuario(AbstractUser):
    """Usuario del sistema bodega con rol obligatorio (Administrador, Vendedor u otro)."""

    ESTADO_CHOICES = [
        ("activo", "Activo"),
        ("inactivo", "Inactivo"),
    ]

    id_usuario = models.AutoField(primary_key=True)
    id_rol = models.ForeignKey(
        Rol,
        on_delete=models.PROTECT,
        related_name="usuarios",
        verbose_name="Rol",
    )
    nombre_completo = models.CharField(max_length=150, verbose_name="Nombre completo")
    telefono = models.CharField(max_length=25, blank=True, verbose_name="Teléfono")
    estado = models.CharField(
        max_length=20,
        choices=ESTADO_CHOICES,
        default="activo",
        verbose_name="Estado",
    )
    fecha_creacion = models.DateField(auto_now_add=True)

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"
        ordering = ["nombre_completo", "username"]

    def __str__(self):
        return self.nombre_completo or self.username

    @property
    def es_administrador(self):
        if self.is_superuser:
            return True
        return bool(self.id_rol_id and self.id_rol.es_administrador)

    @property
    def es_vendedor(self):
        return bool(self.id_rol_id and self.id_rol.nombre_rol.strip().lower() == "vendedor")

    @property
    def puede(self):
        if self.is_superuser or self.es_administrador:
            mapa = {clave: True for clave in TODAS_LAS_CLAVES}
            mapa["usuarios"] = True
            return mapa
        activos = self.id_rol.modulos_activos if self.id_rol_id else frozenset()
        mapa = {clave: clave in activos for clave in TODAS_LAS_CLAVES}
        mapa["usuarios"] = False
        return mapa

    def tiene_modulo(self, *claves):
        if self.is_superuser or self.es_administrador:
            return True
        if not self.id_rol_id:
            return False
        activos = self.id_rol.modulos_activos
        return any(clave in activos for clave in claves)

    def save(self, *args, **kwargs):
        if self.is_superuser and self.id_rol_id is None:
            self.id_rol = Rol.objects.get_or_create(
                nombre_rol="Administrador",
                defaults={
                    "descripcion": "Control total del sistema, incluida la gestión de usuarios y roles."
                },
            )[0]
        if not self.nombre_completo:
            self.nombre_completo = self.get_full_name() or self.username
        self.is_active = self.estado == "activo"
        self.is_staff = self.is_superuser or (
            self.id_rol_id is not None and self.id_rol.es_administrador
        )
        super().save(*args, **kwargs)
