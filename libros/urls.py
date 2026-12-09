# libros/urls.py
from django.urls import path

from .views import (
    VistaDetalleLibro,
    VistaEditarResena,
    VistaListaLibros,
    VistaNuevaResena,
    VistaNuevoLibro,  # nuevo
)

urlpatterns = [
    path("", VistaListaLibros.as_view(), name="lista_libros"),
    path("nuevo/", VistaNuevoLibro.as_view(), name="nuevo_libro"),  # nuevo
    path("<uuid:pk>/", VistaDetalleLibro.as_view(), name="detalle_libro"),
    path("<uuid:pk>/resena/", VistaNuevaResena.as_view(), name="nueva_resena"),
    path("resena/<int:pk>/editar/", VistaEditarResena.as_view(), name="editar_resena"),
]
