from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render

from apps.usuarios.permissions import modulo_requerido

from .forms import EmpresaClienteForm
from .models import EmpresaCliente


@login_required
@modulo_requerido("clientes")
def lista_clientes(request):
    q = (request.GET.get("q") or "").strip()
    tipo = (request.GET.get("tipo") or "").strip()

    clientes = EmpresaCliente.objects.annotate(
        total_despachos=Count("despachos", filter=~Q(despachos__estado="cancelada")),
        total_facturado=Sum("facturas__total"),
    )
    if q:
        clientes = clientes.filter(
            Q(nombre__icontains=q)
            | Q(nit__icontains=q)
            | Q(contacto__icontains=q)
            | Q(ciudad__icontains=q)
        )
    if tipo:
        clientes = clientes.filter(tipo=tipo)

    return render(
        request,
        "clientes/clientes_lista.html",
        {
            "pagina": "clientes",
            "clientes": clientes,
            "tipos": EmpresaCliente.TIPO_CHOICES,
            "q": q,
            "tipo_sel": tipo,
        },
    )


@login_required
@modulo_requerido("clientes")
def cliente_nuevo(request):
    form = EmpresaClienteForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cliente = form.save()
        messages.success(request, f"Empresa «{cliente.nombre}» registrada.")
        return redirect("clientes:detalle", pk=cliente.pk)
    return render(
        request,
        "clientes/cliente_form.html",
        {"pagina": "clientes", "form": form, "titulo": "Nueva empresa cliente"},
    )


@login_required
@modulo_requerido("clientes")
def cliente_editar(request, pk):
    cliente = get_object_or_404(EmpresaCliente, pk=pk)
    form = EmpresaClienteForm(request.POST or None, instance=cliente)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Empresa «{cliente.nombre}» actualizada.")
        return redirect("clientes:detalle", pk=cliente.pk)
    return render(
        request,
        "clientes/cliente_form.html",
        {"pagina": "clientes", "form": form, "titulo": f"Editar: {cliente.nombre}", "cliente": cliente},
    )


@login_required
@modulo_requerido("clientes")
def cliente_detalle(request, pk):
    cliente = get_object_or_404(EmpresaCliente, pk=pk)
    despachos = (
        cliente.despachos.select_related("vendedor")
        .prefetch_related("items", "facturas")
        .order_by("-fecha", "-hora_inicio")
    )
    facturas = cliente.facturas.select_related("despacho").order_by("-fecha_emision", "-pk")
    total_facturado = sum(f.total for f in facturas)
    por_cobrar = sum(f.total for f in facturas if f.estado != "pagada")
    return render(
        request,
        "clientes/cliente_detalle.html",
        {
            "pagina": "clientes",
            "cliente": cliente,
            "despachos": despachos,
            "facturas": facturas,
            "total_facturado": total_facturado,
            "por_cobrar": por_cobrar,
        },
    )
