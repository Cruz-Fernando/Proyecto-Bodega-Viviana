from django.urls import path

from . import respaldos, views

app_name = "usuarios"

urlpatterns = [
    path("ingresar/", views.login_view, name="login"),
    path("salir/", views.logout_view, name="logout"),
    path("panel/", views.dashboard, name="dashboard"),
    path("usuarios/", views.usuarios_lista, name="usuarios_lista"),
    path("usuarios/nuevo/", views.usuario_nuevo, name="usuario_nuevo"),
    path("usuarios/<int:pk>/editar/", views.usuario_editar, name="usuario_editar"),
    path("usuarios/<int:pk>/eliminar/", views.usuario_eliminar, name="usuario_eliminar"),
    path("roles/", views.roles_lista, name="roles_lista"),
    path("roles/nuevo/", views.rol_nuevo, name="rol_nuevo"),
    path("roles/<int:pk>/editar/", views.rol_editar, name="rol_editar"),
    path("roles/<int:pk>/eliminar/", views.rol_eliminar, name="rol_eliminar"),
    path("respaldos/", respaldos.centro_respaldos, name="respaldos"),
    path("respaldos/completo/excel/", respaldos.respaldo_completo_excel, name="respaldo_excel"),
    path("respaldos/completo/csv/", respaldos.respaldo_completo_csv_zip, name="respaldo_csv_zip"),
    path("respaldos/<str:modulo>/<str:formato>/", respaldos.exportar_modulo, name="exportar_modulo"),
]
