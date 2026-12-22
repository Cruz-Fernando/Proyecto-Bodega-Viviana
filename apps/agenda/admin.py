from django.contrib import admin
from .models import DespachoVenta, Factura, ItemDespacho

admin.site.register(DespachoVenta)
admin.site.register(ItemDespacho)
admin.site.register(Factura)
