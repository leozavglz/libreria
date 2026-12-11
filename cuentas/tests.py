# cuentas/tests.py
import re  # nuevo
from allauth.account.models import EmailAddress  # nuevo
from allauth.socialaccount.models import SocialApp
from django.conf import settings  # nuevo
from django.contrib.auth import get_user_model
from django.core import mail  # nuevo
from django.core.cache import cache  # nuevo
from django.test import TestCase, override_settings  # nuevo
from django.urls import resolve, reverse
from django.contrib.auth.hashers import make_password  # nuevo
from allauth.mfa.models import Authenticator  # nuevo


class PruebasUsuarioPersonalizado(TestCase):
    def test_crear_usuario(self):
        Usuario = get_user_model()
        usuario = Usuario.objects.create_user(
            username="ana",
            email="ana@ejemplo.mx",
            password="Clave-segura-2026",
        )
        self.assertEqual(usuario.username, "ana")
        self.assertEqual(usuario.email, "ana@ejemplo.mx")
        self.assertTrue(usuario.is_active)
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertIsNone(usuario.fecha_nacimiento)

    def test_crear_superusuario(self):
        Usuario = get_user_model()
        admin = Usuario.objects.create_superuser(
            username="jefa",
            email="jefa@ejemplo.mx",
            password="Clave-segura-2026",
        )
        self.assertEqual(admin.username, "jefa")
        self.assertEqual(admin.email, "jefa@ejemplo.mx")
        self.assertTrue(admin.is_active)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)


class PruebasRegistro(TestCase):
    def setUp(self):
        cache.clear()  # nuevo
        url = reverse("account_signup")
        self.respuesta = self.client.get(url)

    def test_plantilla_registro(self):
        self.assertEqual(self.respuesta.status_code, 200)
        self.assertTemplateUsed(self.respuesta, "account/signup.html")
        self.assertTemplateUsed(self.respuesta, "_base.html")
        self.assertContains(self.respuesta, "Registrarse")
        self.assertNotContains(self.respuesta, "Hola, ¿estás perdido?")

    def test_formulario_registro(self):
        self.assertContains(self.respuesta, "csrfmiddlewaretoken")
        self.assertContains(self.respuesta, "form-control")
        self.assertContains(self.respuesta, 'name="email"')
        self.assertNotContains(self.respuesta, 'name="username"')

    def test_url_resuelve_vista_registro(self):
        vista = resolve("/cuentas/signup/")
        self.assertEqual(vista.url_name, "account_signup")

    def test_registro_crea_usuario(self):
        respuesta = self.client.post(
            reverse("account_signup"),
            {
                "email": "lectora@ejemplo.mx",
                "password1": "Clave-segura-2026",
                "password2": "Clave-segura-2026",
            },
        )
        self.assertRedirects(
            respuesta, reverse("account_email_verification_sent")
        )  # nuevo
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)  # nuevo
        usuario = get_user_model().objects.get(email="lectora@ejemplo.mx")
        self.assertEqual(usuario.username, "lectora")
        self.assertEqual(len(mail.outbox), 1)  # nuevo
        self.assertEqual(
            mail.outbox[0].subject, "[Librería] Confirma tu correo electrónico"
        )  # nuevo
        self.assertEqual(
            mail.outbox[0].from_email, settings.DEFAULT_FROM_EMAIL
        )  # nuevo


class PruebasIngreso(TestCase):
    def setUp(self):
        cache.clear()  # nuevo
        self.usuario = get_user_model().objects.create_user(
            username="ana",
            email="ana@ejemplo.mx",
            password="Clave-segura-2026",
        )
        EmailAddress.objects.create(  # nuevo
            user=self.usuario, email=self.usuario.email, verified=True, primary=True
        )

    def test_ingreso_con_email(self):
        respuesta = self.client.post(
            reverse("account_login"),
            {"login": "ana@ejemplo.mx", "password": "Clave-segura-2026"},
            follow=True,
        )
        self.assertRedirects(respuesta, reverse("inicio"))
        self.assertContains(respuesta, "ana@ejemplo.mx")

    def test_ingreso_con_usuario_no_funciona(self):
        respuesta = self.client.post(
            reverse("account_login"),
            {"login": "ana", "password": "Clave-segura-2026"},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)

    def test_ingreso_sin_confirmar_no_entra(self):  # nuevo
        EmailAddress.objects.update(verified=False)
        respuesta = self.client.post(
            reverse("account_login"),
            {"login": "ana@ejemplo.mx", "password": "Clave-segura-2026"},
        )
        self.assertRedirects(respuesta, reverse("account_email_verification_sent"))
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)

    def test_bloqueo_tras_cinco_intentos_fallidos(self):  # nuevo
        url = reverse("account_login")
        for _ in range(5):
            self.client.post(
                url, {"login": "ana@ejemplo.mx", "password": "otra-clave-2026"}
            )
        respuesta = self.client.post(
            url, {"login": "ana@ejemplo.mx", "password": "Clave-segura-2026"}
        )
        self.assertContains(respuesta, "Demasiados intentos fallidos")
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)


class PruebasCorreo(TestCase):  # nuevo
    def setUp(self):
        cache.clear()

    def enlace_del_correo(self):
        return re.search(r"http://testserver(\S+)", mail.outbox[-1].body).group(1)

    def test_confirmar_correo(self):
        self.client.post(
            reverse("account_signup"),
            {
                "email": "lectora@ejemplo.mx",
                "password1": "Clave-segura-2026",
                "password2": "Clave-segura-2026",
            },
        )
        enlace = self.enlace_del_correo()
        respuesta = self.client.get(enlace)
        self.assertContains(respuesta, "¿Confirmas que")
        respuesta = self.client.post(enlace)
        self.assertRedirects(respuesta, reverse("inicio"))
        self.assertTrue(respuesta.wsgi_request.user.is_authenticated)
        self.assertTrue(EmailAddress.objects.get(email="lectora@ejemplo.mx").verified)

    def test_enlace_invalido(self):
        respuesta = self.client.get(reverse("account_confirm_email", args=["xyz"]))
        self.assertContains(respuesta, "no es válido")

    def test_reiniciar_contrasena(self):
        usuario = get_user_model().objects.create_user(
            username="ana", email="ana@ejemplo.mx", password="Clave-vieja-2026"
        )
        EmailAddress.objects.create(
            user=usuario, email=usuario.email, verified=True, primary=True
        )
        respuesta = self.client.post(
            reverse("account_reset_password"), {"email": "ana@ejemplo.mx"}
        )
        self.assertRedirects(respuesta, reverse("account_reset_password_done"))
        self.assertEqual(mail.outbox[0].subject, "[Librería] Restablece tu contraseña")
        respuesta = self.client.get(self.enlace_del_correo(), follow=True)
        formulario = respuesta.redirect_chain[-1][0]
        respuesta = self.client.post(
            formulario,
            {"password1": "Clave-nueva-2026", "password2": "Clave-nueva-2026"},
        )
        self.assertRedirects(respuesta, reverse("account_reset_password_from_key_done"))
        usuario.refresh_from_db()
        self.assertTrue(usuario.check_password("Clave-nueva-2026"))

    def test_pagina_reinicio_enviado(self):  # reto
        respuesta = self.client.get(reverse("account_reset_password_done"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "account/password_reset_done.html")
        self.assertContains(respuesta, "Revisa tu correo")

    def test_reinicio_correo_inexistente(self):  # reto
        respuesta = self.client.post(
            reverse("account_reset_password"), {"email": "nadie@ejemplo.mx"}
        )
        self.assertRedirects(respuesta, reverse("account_reset_password_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "[Librería] Cuenta desconocida")


class PruebasSesion(TestCase):  # reto
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="sesion",
            email="sesion@ejemplo.mx",
            password="Clave-segura-2026",
        )

    def test_plantilla_login(self):
        respuesta = self.client.get(reverse("account_login"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "account/login.html")

    def test_inicio_con_sesion(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse("inicio"))
        self.assertContains(respuesta, "Hola, sesion@ejemplo.mx")
        self.assertNotContains(respuesta, "Te damos la bienvenida")

    def test_inicio_sin_sesion(self):
        respuesta = self.client.get(reverse("inicio"))
        self.assertContains(respuesta, "Te damos la bienvenida a la Librería.")
        self.assertNotContains(respuesta, "Hola,")

    def test_cerrar_sesion(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse("account_logout"))
        self.assertRedirects(respuesta, reverse("inicio"))
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)


@override_settings(SOCIALACCOUNT_PROVIDERS={})  # nuevo
class PruebasRedesSociales(TestCase):
    proveedores = ["discord", "github", "gitlab", "google"]

    def test_sin_aplicaciones_no_hay_botones(self):
        respuesta = self.client.get(reverse("account_login"))
        self.assertNotContains(respuesta, "Continuar con")

    def test_botones_de_proveedores(self):
        for proveedor in self.proveedores:
            SocialApp.objects.create(
                provider=proveedor,
                name=proveedor,
                client_id="id-de-prueba",
                secret="secreto-de-prueba",
            )
        respuesta = self.client.get(reverse("account_login"))
        for nombre in ["Discord", "GitHub", "GitLab", "Google"]:
            self.assertContains(respuesta, f"Continuar con {nombre}")

    def test_github_redirige_al_proveedor(self):
        SocialApp.objects.create(
            provider="github",
            name="GitHub",
            client_id="id-de-prueba",
            secret="secreto-de-prueba",
        )
        respuesta = self.client.post(reverse("github_login"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(
            respuesta["Location"].startswith("https://github.com/login/oauth/authorize")
        )
        self.assertIn("client_id=id-de-prueba", respuesta["Location"])
        self.assertIn("github%2Flogin%2Fcallback", respuesta["Location"])

    @override_settings(  # nuevo
        SOCIALACCOUNT_PROVIDERS={
            "google": {
                "APPS": [{"client_id": "id-de-prueba", "secret": "secreto-de-prueba"}],
                "AUTH_PARAMS": {"prompt": "select_account"},
            },
        }
    )
    def test_google_pide_selector_de_cuentas(self):
        respuesta = self.client.post(reverse("google_login"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("accounts.google.com", respuesta["Location"])
        self.assertIn("prompt=select_account", respuesta["Location"])


class PruebasContrasenas(TestCase):  # nuevo
    def test_contrasena_nueva_se_guarda_con_argon2(self):
        usuario = get_user_model().objects.create_user(
            username="ana", email="ana@ejemplo.mx", password="Clave-segura-2026"
        )
        self.assertTrue(usuario.password.startswith("argon2$"))

    def test_contrasena_antigua_pbkdf2_sigue_sirviendo_y_se_actualiza(self):
        usuario = get_user_model().objects.create_user(
            username="ana", email="ana@ejemplo.mx"
        )
        usuario.password = make_password("Clave-segura-2026", hasher="pbkdf2_sha256")
        usuario.save()
        self.assertTrue(usuario.password.startswith("pbkdf2_sha256$"))

        self.assertTrue(usuario.check_password("Clave-segura-2026"))

        usuario.refresh_from_db()
        self.assertTrue(usuario.password.startswith("argon2$"))


class PruebasMFAStaff(TestCase):  # nuevo
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.staff = Usuario.objects.create_user(
            username="jefa",
            email="jefa@ejemplo.mx",
            password="Clave-segura-2026",
            is_staff=True,
        )
        cls.lector = Usuario.objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )

    def test_staff_sin_2fa_es_enviado_a_activarlo(self):
        self.client.force_login(self.staff)
        respuesta = self.client.get(reverse("lista_libros"))
        self.assertRedirects(
            respuesta, reverse("mfa_activate_totp"), fetch_redirect_response=False
        )

    def test_staff_sin_2fa_puede_entrar_a_las_paginas_de_cuenta(self):
        self.client.force_login(self.staff)
        respuesta = self.client.get(reverse("mfa_index"))
        self.assertEqual(respuesta.status_code, 200)

    def test_staff_con_2fa_navega_normal(self):
        Authenticator.objects.create(
            user=self.staff, type=Authenticator.Type.TOTP, data={}
        )
        self.client.force_login(self.staff)
        respuesta = self.client.get(reverse("lista_libros"))
        self.assertEqual(respuesta.status_code, 200)

    def test_lector_sin_2fa_no_es_molestado(self):
        self.client.force_login(self.lector)
        respuesta = self.client.get(reverse("lista_libros"))
        self.assertEqual(respuesta.status_code, 200)

    def test_login_del_admin_pasa_por_allauth(self):
        respuesta = self.client.get(reverse("admin:login"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("account_login"), respuesta["Location"])
