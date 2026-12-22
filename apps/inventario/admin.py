from django.contrib import admin
from .models import Categoria, MovimientoInventario, Producto

admin.site.register(Categoria)
admin.site.register(Producto)
admin.site.register(MovimientoInventario)
