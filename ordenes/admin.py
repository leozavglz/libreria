# ordenes/admin.py
from django.contrib import admin, messages

from .models import Orden


@admin.register(Orden)
class OrdenAdmin(admin.ModelAdmin):
    list_display = ["libro", "comprador", "precio", "estado", "creada"]
    list_filter = ["estado"]
    readonly_fields = ["sesion_stripe", "fecha_pago"]
    actions = ["cancelar_pendientes"]  # nuevo

    def has_cancelar_permission(self, request):  # nuevo
        return request.user.has_perm("ordenes.cancelar_ordenes")  # nuevo

    @admin.action(  # nuevo
        description="Cancelar órdenes pendientes seleccionadas",  # nuevo
        permissions=["cancelar"],  # nuevo
    )  # nuevo
    def cancelar_pendientes(self, request, queryset):  # nuevo
        total = queryset.count()  # nuevo
        canceladas = queryset.filter(estado=Orden.Estado.PENDIENTE).update(  # nuevo
            estado=Orden.Estado.CANCELADA  # nuevo
        )  # nuevo
        self.message_user(  # nuevo
            request, f"Órdenes canceladas: {canceladas}.", messages.SUCCESS  # nuevo
        )  # nuevo
        if total > canceladas:  # nuevo
            self.message_user(  # nuevo
                request,  # nuevo
                f"{total - canceladas} no se cancelaron porque ya estaban "  # nuevo
                "pagadas o canceladas.",  # nuevo
                messages.WARNING,  # nuevo
            )  # nuevo
