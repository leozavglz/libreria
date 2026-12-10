# libros/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import Libro, Resena


class ResenaInline(admin.TabularInline):
    model = Resena
    extra = 0
    readonly_fields = ["fecha"]


@admin.register(Libro)
class LibroAdmin(admin.ModelAdmin):
    list_display = ["vista_previa", "titulo", "autor", "precio"]  # cambia
    list_display_links = ["titulo"]
    search_fields = ["titulo", "autor"]
    inlines = [ResenaInline]

    @admin.display(description="Portada")
    def vista_previa(self, obj):  # cambia
        archivo = obj.miniatura or obj.portada  # cambia
        if not archivo:
            return "—"
        return format_html('<img src="{}" width="30">', archivo.url)
