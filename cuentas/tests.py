# cuentas/tests.py
from allauth.socialaccount.models import SocialApp
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings  # nuevo
from django.urls import resolve, reverse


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
        self.assertRedirects(respuesta, reverse("inicio"))
        usuario = get_user_model().objects.get(email="lectora@ejemplo.mx")
        self.assertEqual(usuario.username, "lectora")


class PruebasIngreso(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            username="ana",
            email="ana@ejemplo.mx",
            password="Clave-segura-2026",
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
