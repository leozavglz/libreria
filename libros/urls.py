# libros/urls.py
from django.urls import path

from .views import (
    VistaDetalleLibro,
    VistaEditarLibro,
    VistaEditarResena,
    VistaEliminarResena,  # nuevo
    VistaListaLibros,
    VistaNuevaResena,
    VistaNuevoLibro,
)

urlpatterns = [
    path("", VistaListaLibros.as_view(), name="lista_libros"),
    path("nuevo/", VistaNuevoLibro.as_view(), name="nuevo_libro"),
    path("<uuid:pk>/", VistaDetalleLibro.as_view(), name="detalle_libro"),
    path("<uuid:pk>/editar/", VistaEditarLibro.as_view(), name="editar_libro"),
    path("<uuid:pk>/resena/", VistaNuevaResena.as_view(), name="nueva_resena"),
    path("resena/<int:pk>/editar/", VistaEditarResena.as_view(), name="editar_resena"),
    path(  # nuevo
        "resenas/<int:pk>/eliminar/",  # nuevo
        VistaEliminarResena.as_view(),  # nuevo
        name="eliminar_resena",  # nuevo
    ),  # nuevo
]
