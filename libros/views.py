# libros/views.py
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Avg
from django.shortcuts import get_object_or_404
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import FormularioResena
from .models import Libro, Resena


class VistaListaLibros(ListView):
    model = Libro
    context_object_name = "libros"
    template_name = "libros/lista_libros.html"

    def get_queryset(self):
        return Libro.objects.annotate(promedio=Avg("resenas__calificacion")).order_by(
            "titulo"
        )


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
        context["form"] = FormularioResena()
        return context


class VistaNuevaResena(LoginRequiredMixin, CreateView):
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
        return context

    def form_valid(self, form):
        if self.libro.resenas.filter(autor=self.request.user).exists():
            form.add_error(None, "Ya escribiste una reseña de este libro.")
            return self.form_invalid(form)
        form.instance.libro = self.libro
        form.instance.autor = self.request.user
        return super().form_valid(form)


class VistaEditarResena(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Resena
    form_class = FormularioResena
    template_name = "libros/editar_resena.html"

    def test_func(self):
        return self.get_object().autor == self.request.user


class VistaNuevoLibro(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Libro
    fields = ["titulo", "autor", "precio", "portada", "muestra"]
    template_name = "libros/nuevo_libro.html"

    def test_func(self):
        return self.request.user.is_staff


class VistaEditarLibro(LoginRequiredMixin, UserPassesTestMixin, UpdateView):  # nuevo
    model = Libro  # nuevo
    fields = ["titulo", "autor", "precio", "portada", "muestra"]  # nuevo
    template_name = "libros/editar_libro.html"  # nuevo

    def test_func(self):  # nuevo
        return self.request.user.is_staff  # nuevo
