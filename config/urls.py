# config/urls.py
from allauth.account.decorators import secure_admin_login  # nuevo
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

admin.autodiscover()  # nuevo
admin.site.login = secure_admin_login(admin.site.login)  # nuevo

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("cuentas/", include("allauth.urls")),
    path("libros/", include("libros.urls")),
    path("ordenes/", include("ordenes.urls")),
    path("", include("paginas.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if "debug_toolbar" in settings.INSTALLED_APPS:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += debug_toolbar_urls()
