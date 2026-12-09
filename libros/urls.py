# libros/urls.py
from django.urls import path

from .views import (  # nuevo
    VistaDetalleLibro,
    VistaEditarResena,  # nuevo
    VistaListaLibros,
    VistaNuevaResena,
)

urlpatterns = [
    path("", VistaListaLibros.as_view(), name="lista_libros"),
    path("<uuid:pk>/", VistaDetalleLibro.as_view(), name="detalle_libro"),
    path("<uuid:pk>/resena/", VistaNuevaResena.as_view(), name="nueva_resena"),
    path(
        "resena/<int:pk>/editar/", VistaEditarResena.as_view(), name="editar_resena"
    ),  # nuevo
]
