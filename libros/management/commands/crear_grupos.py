# libros/management/commands/crear_grupos.py
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError

GRUPOS = {
    "Catálogo": [
        "libros.add_libro",
        "libros.change_libro",
        "libros.delete_libro",
        "libros.view_libro",
    ],
    "Moderación": ["libros.moderar_resenas"],
    "Ventas": ["ordenes.view_orden", "ordenes.cancelar_ordenes"],  # nuevo
}


class Command(BaseCommand):
    help = "Crea los grupos de la librería con sus permisos (se puede correr varias veces)."

    def handle(self, *args, **options):
        for nombre, claves in GRUPOS.items():
            permisos = []
            for clave in claves:
                app, codename = clave.split(".")
                try:
                    permisos.append(
                        Permission.objects.get(
                            content_type__app_label=app, codename=codename
                        )
                    )
                except Permission.DoesNotExist:
                    raise CommandError(
                        f"Falta el permiso «{clave}» para «{nombre}». "
                        "¿Ya corriste migrate?"
                    )
            grupo, creado = Group.objects.get_or_create(name=nombre)
            grupo.permissions.set(permisos)
            accion = "Creado" if creado else "Actualizado"
            self.stdout.write(
                self.style.SUCCESS(f"{accion}: {nombre} ({len(permisos)} permisos)")
            )
