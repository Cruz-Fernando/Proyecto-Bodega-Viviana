"""Carga roles, usuarios demo, empresas clientes, inventario, agenda y facturas."""

from datetime import time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.agenda.models import DespachoVenta, Factura, ItemDespacho
from apps.clientes.models import EmpresaCliente
from apps.inventario.models import Categoria, MovimientoInventario, Producto
from apps.usuarios.models import Rol, Usuario
from apps.usuarios.modulos import MODULOS_POR_DEFECTO


class Command(BaseCommand):
    help = "Carga datos de demostración para bodega (Administrador, Vendedor, clientes, inventario y calendario)."

    def handle(self, *args, **options):
        # 1. Roles iniciales
        rol_admin, _ = Rol.objects.get_or_create(
            nombre_rol="Administrador",
            defaults={
                "descripcion": "Control total del sistema, incluida la gestión de usuarios, roles y reportes.",
                "modulos": MODULOS_POR_DEFECTO["administrador"],
            },
        )
        rol_vendedor, _ = Rol.objects.get_or_create(
            nombre_rol="Vendedor",
            defaults={
                "descripcion": "Gestión comercial: empresas clientes, calendario, agendar entregas y facturación.",
                "modulos": MODULOS_POR_DEFECTO["vendedor"],
            },
        )

        # 2. Usuarios demo
        admin_user, created = Usuario.objects.get_or_create(
            username="admin",
            defaults={
                "nombre_completo": "Administrador Principal",
                "email": "admin@bodega.local",
                "id_rol": rol_admin,
                "estado": "activo",
                "is_superuser": True,
                "is_staff": True,
            },
        )
        if created:
            admin_user.set_password("admin123")
            admin_user.save()

        vend1, created = Usuario.objects.get_or_create(
            username="vendedor",
            defaults={
                "nombre_completo": "Carlos Méndez",
                "email": "carlos@bodega.local",
                "telefono": "+57 310 555 0101",
                "id_rol": rol_vendedor,
                "estado": "activo",
            },
        )
        if created:
            vend1.set_password("vendedor123")
            vend1.save()

        vend2, created = Usuario.objects.get_or_create(
            username="laura.ventas",
            defaults={
                "nombre_completo": "Laura Rojas",
                "email": "laura@bodega.local",
                "telefono": "+57 312 555 0198",
                "id_rol": rol_vendedor,
                "estado": "activo",
            },
        )
        if created:
            vend2.set_password("vendedor123")
            vend2.save()

        # 3. Categorías (Alimentos y Mascotas)
        cats_data = [
            ("Despensa y granos", "alimentos", "Arroz, granos, aceites y secos"),
            ("Lácteos y huevos", "alimentos", "Productos refrigerados y de granja"),
            ("Bebidas", "alimentos", "Jugos, café y bebidas por caja"),
            ("Snacks y panadería", "alimentos", "Panadería y frutos secos"),
            ("Alimento mascotas", "mascotas", "Concentrados y comida húmeda perros/gatos"),
            ("Higiene mascota", "mascotas", "Arena sanitaria, champú y cuidado"),
            ("Accesorios y premios", "mascotas", "Snacks, correas y comederos"),
        ]
        cats = {}
        for nombre, linea, desc in cats_data:
            obj, _ = Categoria.objects.get_or_create(
                nombre=nombre, defaults={"linea": linea, "descripcion": desc}
            )
            cats[nombre] = obj

        # 4. Productos
        prods_data = [
            ("ALI-001", "Arroz Extra Grano Largo 1 kg", "Despensa y granos", 120, 30, "6200", "kg", "Molinos del Sur", "Pasillo 1 · Granos"),
            ("ALI-002", "Lentejas Seleccionadas 500 g", "Despensa y granos", 85, 25, "5400", "pq", "Molinos del Sur", "Pasillo 1 · Granos"),
            ("ALI-003", "Aceite de Oliva Extra Virgen 500 ml", "Despensa y granos", 14, 18, "24500", "bot", "Alimentos del Valle", "Pasillo 1 · Est. 3"),
            ("LAC-001", "Leche Entera Fresca 1 L", "Lácteos y huevos", 70, 24, "5800", "lt", "Granja La Pradera", "Refrigerador A"),
            ("LAC-002", "Huevos de Campo (panal x30)", "Lácteos y huevos", 10, 15, "19500", "cja", "Granja La Pradera", "Refrigerador A"),
            ("LAC-003", "Yogur Griego Natural 900 g", "Lácteos y huevos", 32, 12, "12800", "und", "Granja La Pradera", "Refrigerador A"),
            ("BEB-001", "Jugo Natural de Naranja 1 L", "Bebidas", 48, 16, "8500", "bot", "Frutales del Norte", "Pasillo 2 · Bebidas"),
            ("BEB-002", "Café Tostado Molido 250 g", "Bebidas", 42, 14, "16900", "pq", "Tostadora Sierra", "Pasillo 2 · Desayuno"),
            ("SNK-001", "Pan Integral Artesanal", "Snacks y panadería", 0, 10, "8900", "pq", "Panificadora Sol", "Mostrador · Pan"),
            ("SNK-002", "Mix de Frutos Secos 200 g", "Snacks y panadería", 55, 16, "11500", "pq", "Alimentos del Valle", "Pasillo 2 · Snacks"),
            ("MAS-001", "Croquetas Perro Adulto Pollo 15 kg", "Alimento mascotas", 26, 8, "128000", "bol", "PetNutri Mayorista", "Zona Mascotas · Perros"),
            ("MAS-002", "Alimento Gato Salmón 3 kg", "Alimento mascotas", 7, 12, "56000", "bol", "PetNutri Mayorista", "Zona Mascotas · Gatos"),
            ("MAS-003", "Comida Húmeda Gato Atún 85 g", "Alimento mascotas", 140, 40, "5200", "lat", "VetCare Mayorista", "Zona Mascotas · Gatos"),
            ("HIG-001", "Arena Sanitaria Aglomerante 5 kg", "Higiene mascota", 0, 10, "29500", "bol", "VetCare Mayorista", "Zona Mascotas · Higiene"),
            ("HIG-002", "Champú Antipulgas Canino 400 ml", "Higiene mascota", 28, 10, "23000", "bot", "VetCare Mayorista", "Zona Mascotas · Higiene"),
            ("ACC-001", "Galletas Premio para Perro 300 g", "Accesorios y premios", 44, 15, "13900", "pq", "PetNutri Mayorista", "Mostrador · Premios"),
        ]
        prods = {}
        for sku, nombre, cat_n, stock, min_s, precio, unit, prov, ubic in prods_data:
            obj, was_created = Producto.objects.get_or_create(
                sku=sku,
                defaults={
                    "nombre": nombre,
                    "categoria": cats[cat_n],
                    "stock": stock,
                    "stock_minimo": min_s,
                    "precio_venta": Decimal(precio),
                    "unidad": unit,
                    "proveedor": prov,
                    "ubicacion": ubic,
                },
            )
            prods[sku] = obj
            if was_created and stock > 0:
                MovimientoInventario.objects.create(
                    producto=obj,
                    tipo="ENTRADA",
                    cantidad=stock,
                    stock_anterior=0,
                    stock_nuevo=stock,
                    usuario=admin_user,
                    observacion="Inventario inicial de bodega",
                )

        # 5. Empresas clientes
        clientes_data = [
            ("Supermercado El Ahorro", "supermercado", "900.214.510-3", "Marta Gómez", "+57 300 412 8890", "compras@elahorro.co", "Av. Libertadores #14-20", "Cúcuta"),
            ("Franquicia Mascotas Express", "franquicia", "901.552.104-8", "Andrés Pardo", "+57 311 609 4412", "logistica@mascotasexpress.co", "C.C. Ventura Local 112", "Cúcuta"),
            ("Clínica Veterinaria Huellas", "veterinaria", "807.019.334-1", "Dra. Sofía Ruiz", "+57 315 220 7740", "admin@huellasvet.co", "Calle 11 #4E-55", "Cúcuta"),
            ("MiniMarket El Parque", "minimarket", "900.887.211-5", "Julián Ortega", "+57 320 998 3310", "pedidos@elparque.co", "Barrio Caobos Cra. 2 #15-10", "Cúcuta"),
            ("Café Aroma Central", "restaurante", "901.102.775-2", "Valeria Díaz", "+57 301 774 2219", "compras@cafearoma.co", "Av. 0 #10-45", "Cúcuta"),
            ("Pet Shop Bigotes", "veterinaria", "900.663.490-0", "Diego Mora", "+57 316 401 6650", "ventas@bigotespet.co", "Av. Guaimaral #8-32", "Cúcuta"),
        ]
        clientes = {}
        for nombre, tipo, nit, contacto, tel, correo, direc, ciudad in clientes_data:
            obj, _ = EmpresaCliente.objects.get_or_create(
                nombre=nombre,
                defaults={
                    "tipo": tipo,
                    "nit": nit,
                    "contacto": contacto,
                    "telefono": tel,
                    "correo": correo,
                    "direccion": direc,
                    "ciudad": ciudad,
                },
            )
            clientes[nombre] = obj

        # 6. Despachos y facturas demo (solo si aún no hay despachos)
        if not DespachoVenta.objects.exists():
            hoy = timezone.localdate()
            agenda_demo = [
                ("Supermercado El Ahorro", vend1, "venta_entrega", hoy, time(9, 0), time(10, 30), "programada", "emitida", "TRANSFERENCIA", [("ALI-001", 25), ("ALI-002", 15)], "Muelle 2 · recepción alimentos"),
                ("Franquicia Mascotas Express", vend2, "franquicia", hoy, time(14, 0), time(15, 30), "programada", "pendiente", "CREDITO_15", [("MAS-001", 6), ("MAS-003", 30)], "Pedido quincenal franquicia"),
                ("Clínica Veterinaria Huellas", vend1, "reposicion", hoy + timedelta(days=1), time(10, 0), time(11, 0), "programada", "emitida", "TRANSFERENCIA", [("MAS-001", 4), ("HIG-002", 8)], "Recepción lateral clínica"),
                ("Café Aroma Central", vend2, "venta_entrega", hoy + timedelta(days=2), time(8, 30), time(9, 30), "programada", "pagada", "NEQUI", [("BEB-002", 12), ("LAC-001", 10)], "Pago anticipado por Nequi"),
                ("Pet Shop Bigotes", vend1, "venta_entrega", hoy - timedelta(days=1), time(11, 0), time(12, 0), "programada", "pendiente", "CREDITO_30", [("MAS-002", 5), ("ACC-001", 10)], "Confirmar reprogramación de entrega"),
                ("MiniMarket El Parque", vend2, "venta_entrega", hoy - timedelta(days=3), time(9, 30), time(10, 30), "completada", "pagada", "EFECTIVO", [("ALI-001", 15), ("BEB-001", 12)], "Entregado y firmado"),
            ]

            for cli_n, vend, tipo, fecha, hi, hf, est, est_fac, medio, items, obs in agenda_demo:
                despacho = DespachoVenta.objects.create(
                    cliente=clientes[cli_n],
                    vendedor=vend,
                    tipo=tipo,
                    fecha=fecha,
                    hora_inicio=hi,
                    hora_fin=hf,
                    estado=est,
                    stock_descontado=(est == "completada"),
                    observaciones=obs,
                )
                total = Decimal("0.00")
                for sku, qty in items:
                    prod = prods[sku]
                    it = ItemDespacho.objects.create(
                        despacho=despacho,
                        producto=prod,
                        cantidad=qty,
                        precio_unitario=prod.precio_venta,
                    )
                    total += it.subtotal
                Factura.objects.create(
                    numero=Factura.generar_numero(),
                    despacho=despacho,
                    cliente=despacho.cliente,
                    fecha_emision=min(fecha, hoy),
                    fecha_entrega=fecha,
                    medio_pago=medio,
                    estado=est_fac,
                    total=total,
                    notas=obs,
                )

        # 7. Recordatorios de facturación (solo si aún no existen)
        from apps.facturacion.models import RecordatorioFacturacion
        if not RecordatorioFacturacion.objects.exists():
            hoy = timezone.localdate()
            for fac in Factura.objects.exclude(estado="pagada").select_related("cliente")[:3]:
                offset = -1 if fac.estado == "pendiente" else 0
                RecordatorioFacturacion.objects.create(
                    cliente=fac.cliente,
                    factura=fac,
                    tipo="cobro",
                    titulo=f"Cobro factura {fac.numero}",
                    fecha_venta=fac.fecha_emision,
                    fecha_cobro=hoy + timedelta(days=offset),
                    monto=fac.total,
                    medio_pago=fac.medio_pago,
                    prioridad="alta",
                    estado="pendiente",
                    nota="Confirmar comprobante de pago con tesorería.",
                    creado_por=admin_user,
                )
            if "Supermercado El Ahorro" in clientes:
                RecordatorioFacturacion.objects.create(
                    cliente=clientes["Supermercado El Ahorro"],
                    tipo="venta",
                    titulo="Reposición mensual alimentos y granos",
                    fecha_venta=hoy + timedelta(days=4),
                    fecha_cobro=hoy + timedelta(days=4),
                    monto=Decimal("450000.00"),
                    medio_pago="TRANSFERENCIA",
                    prioridad="media",
                    estado="pendiente",
                    nota="Llamar a Marta Gómez para confirmar cantidades.",
                    creado_por=vend1,
                )

        self.stdout.write(self.style.SUCCESS("Datos demo cargados correctamente."))
        self.stdout.write("  Admin:    admin / admin123")
        self.stdout.write("  Vendedor: vendedor / vendedor123")
        self.stdout.write("  Vendedor: laura.ventas / vendedor123")
