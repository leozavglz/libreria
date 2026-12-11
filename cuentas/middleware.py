# cuentas/middleware.py
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.shortcuts import redirect


class ExigirMFAParaStaff:
    """Si el usuario es staff y no tiene 2FA, solo puede entrar a configurarlo."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        permitidas = ("/cuentas/", settings.STATIC_URL, settings.MEDIA_URL)
        usuario = request.user
        if (
            usuario.is_authenticated
            and usuario.is_staff
            and not request.path.startswith(permitidas)
            and not is_mfa_enabled(usuario, types=["totp"])
        ):
            return redirect("mfa_activate_totp")
        return self.get_response(request)
