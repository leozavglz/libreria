# libros/management/commands/crear_grupos.py
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError

GRUPOS = {
    "Catálogo": ["add_libro", "change_libro", "delete_libro", "view_libro"],
    "Moderación": ["moderar_resenas"],
}


class Command(BaseCommand):
    help = "Crea los grupos de la librería con sus permisos (se puede correr varias veces)."

    def handle(self, *args, **options):
        for nombre, codenames in GRUPOS.items():
            permisos = Permission.objects.filter(
                content_type__app_label="libros", codename__in=codenames
            )
            if permisos.count() != len(codenames):
                raise CommandError(
                    f"Faltan permisos para «{nombre}». ¿Ya corriste migrate?"
                )
            grupo, creado = Group.objects.get_or_create(name=nombre)
            grupo.permissions.set(permisos)
            accion = "Creado" if creado else "Actualizado"
            self.stdout.write(
                self.style.SUCCESS(f"{accion}: {nombre} ({permisos.count()} permisos)")
            )
