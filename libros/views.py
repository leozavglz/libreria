# libros/views.py
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
    UserPassesTestMixin,
)
from django.contrib.messages.views import SuccessMessageMixin
from django.core.cache import cache  # nuevo
from django.core.cache.utils import make_template_fragment_key  # nuevo
from django.contrib.postgres.lookups import Unaccent  # nuevo
from django.contrib.postgres.search import (  # nuevo
    SearchQuery,  # nuevo
    SearchRank,  # nuevo
    SearchVector,  # nuevo
)  # nuevo
from django.db.models import (
    Avg,
    Count,
    Exists,
    F,
    OuterRef,
    ProtectedError,
    Q,
    Value,
)


from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from ordenes.models import Orden

from .forms import FormularioResena
from .models import Libro, Resena


def datos_de_resenas(libro):  # nuevo
    return {
        "resenas": libro.resenas.select_related("autor"),
        "estadisticas": libro.resenas.aggregate(
            promedio=Avg("calificacion"), total=Count("id")
        ),
    }


class LimpiarCacheListaMixin:  # nuevo
    def form_valid(self, form):
        respuesta = super().form_valid(form)
        cache.delete(make_template_fragment_key("lista_libros"))
        return respuesta


class VistaListaLibros(ListView):
    model = Libro
    context_object_name = "libros"
    template_name = "libros/lista_libros.html"

    def get_queryset(self):
        return Libro.objects.annotate(promedio=Avg("resenas__calificacion")).order_by(
            "titulo"
        )


class VistaBusqueda(ListView):
    context_object_name = "libros"
    template_name = "libros/busqueda.html"
    paginate_by = 10

    def leer_maximo(self):
        try:
            maximo = Decimal(self.request.GET.get("max", "").strip())
            maximo = maximo.quantize(Decimal("0.01"))
        except InvalidOperation:
            return None
        if not maximo.is_finite() or maximo < 0:
            return None
        return maximo

    def get_queryset(self):
        self.consulta = self.request.GET.get("q", "").strip()
        self.maximo = self.leer_maximo()
        if not self.consulta and self.maximo is None:
            return Libro.objects.none()
        libros = Libro.objects.annotate(promedio=Avg("resenas__calificacion")).order_by(
            "titulo"
        )
        if self.consulta:
            consulta = SearchQuery(  # nuevo
                Unaccent(Value(self.consulta)),  # nuevo
                config="spanish",  # nuevo
                search_type="websearch",  # nuevo
            )  # nuevo
            vector = SearchVector(  # nuevo
                Unaccent("titulo"), weight="A", config="spanish"  # nuevo
            ) + SearchVector(
                Unaccent("autor"), weight="B", config="spanish"
            )  # nuevo
            resenas = Resena.objects.annotate(  # nuevo
                busqueda=SearchVector(Unaccent("comentario"), config="spanish")  # nuevo
            ).filter(
                libro=OuterRef("pk"), busqueda=consulta
            )  # nuevo
            libros = (  # nuevo
                libros.annotate(  # nuevo
                    busqueda=vector,  # nuevo
                    relevancia=SearchRank(F("busqueda"), consulta),  # nuevo
                )  # nuevo
                .filter(Q(busqueda=consulta) | Exists(resenas))  # nuevo
                .order_by("-relevancia", "titulo")  # nuevo
            )  # nuevo
        if self.maximo is not None:
            libros = libros.filter(precio__lte=self.maximo)
        return libros

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["consulta"] = self.consulta
        context["maximo"] = self.maximo
        parametros = self.request.GET.copy()
        parametros.pop("page", None)
        context["querystring"] = parametros.urlencode()
        return context


class VistaDetalleLibro(DetailView):
    model = Libro
    context_object_name = "libro"
    template_name = "libros/detalle_libro.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["ya_reseno"] = (
            self.request.user.is_authenticated
            and self.object.resenas.filter(autor=self.request.user).exists()
        )
        context["ya_compro"] = (
            self.request.user.is_authenticated
            and self.object.ordenes.filter(
                comprador=self.request.user, estado=Orden.Estado.PAGADA
            ).exists()
        )
        context["form"] = FormularioResena()
        context.update(datos_de_resenas(self.object))
        return context


class VistaNuevaResena(LimpiarCacheListaMixin, LoginRequiredMixin, CreateView):
    model = Resena
    form_class = FormularioResena
    template_name = "libros/detalle_libro.html"
    http_method_names = ["post"]

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.libro = get_object_or_404(Libro, pk=kwargs["pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["libro"] = self.libro
        context.update(datos_de_resenas(self.libro))
        return context

    def form_valid(self, form):
        if self.libro.resenas.filter(autor=self.request.user).exists():
            form.add_error(None, "Ya escribiste una reseña de este libro.")
            return self.form_invalid(form)
        form.instance.libro = self.libro
        form.instance.autor = self.request.user
        return super().form_valid(form)


class VistaEditarResena(
    LimpiarCacheListaMixin, LoginRequiredMixin, UserPassesTestMixin, UpdateView
):
    model = Resena
    form_class = FormularioResena
    template_name = "libros/editar_resena.html"

    def test_func(self):
        return self.get_object().autor == self.request.user


class VistaEliminarResena(
    LimpiarCacheListaMixin,
    LoginRequiredMixin,
    UserPassesTestMixin,
    SuccessMessageMixin,
    DeleteView,
):
    model = Resena
    template_name = "libros/eliminar_resena.html"
    success_message = "Se eliminó la reseña."

    def test_func(self):
        usuario = self.request.user
        return self.get_object().autor == usuario or usuario.has_perm(
            "libros.moderar_resenas"
        )

    def get_success_url(self):
        return self.object.libro.get_absolute_url()


class VistaNuevoLibro(LimpiarCacheListaMixin, PermissionRequiredMixin, CreateView):
    model = Libro
    fields = ["titulo", "autor", "precio", "portada", "muestra"]
    template_name = "libros/nuevo_libro.html"
    permission_required = "libros.add_libro"


class VistaEditarLibro(LimpiarCacheListaMixin, PermissionRequiredMixin, UpdateView):
    model = Libro
    fields = ["titulo", "autor", "precio", "portada", "muestra"]
    template_name = "libros/editar_libro.html"
    permission_required = "libros.change_libro"


class VistaEliminarLibro(
    LimpiarCacheListaMixin, PermissionRequiredMixin, SuccessMessageMixin, DeleteView
):
    model = Libro
    template_name = "libros/eliminar_libro.html"
    success_url = reverse_lazy("lista_libros")
    success_message = "Se eliminó el libro."
    permission_required = "libros.delete_libro"

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                "No se puede eliminar este libro porque ya tiene compras registradas.",
            )
            return redirect(self.object)
