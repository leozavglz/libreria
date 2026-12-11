# ordenes/tests.py
import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.http import urlencode
from django.core import mail
from django.contrib.auth.models import Permission
from allauth.mfa.models import Authenticator  # nuevo

from libros.models import Libro

from .models import Orden

SECRETO_DE_PRUEBA = "whsec_prueba"


def firmar(cuerpo, secreto=SECRETO_DE_PRUEBA):
    marca = int(time.time())
    firma = hmac.new(
        secreto.encode(), f"{marca}.{cuerpo}".encode(), hashlib.sha256
    ).hexdigest()
    return f"t={marca},v1={firma}"


@override_settings(
    STRIPE_SECRET_KEY="sk_test_prueba", STRIPE_WEBHOOK_SECRET=SECRETO_DE_PRUEBA
)
class PruebasOrdenes(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.lectora = get_user_model().objects.create_user(
            username="lectora", email="lectora@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.url = reverse("comprar_libro", args=[cls.libro.pk])

    def test_comprar_requiere_sesion(self):
        respuesta = self.client.post(self.url)
        url_login = f"{reverse('account_login')}?{urlencode({'next': self.url})}"
        self.assertRedirects(respuesta, url_login)
        self.assertFalse(Orden.objects.exists())

    @patch("ordenes.views.cliente_stripe")
    def test_comprar_crea_orden_y_redirige_a_stripe(self, cliente_stripe):
        crear = cliente_stripe.return_value.v1.checkout.sessions.create
        crear.return_value = SimpleNamespace(
            id="cs_test_123", url="https://checkout.stripe.com/c/pay/cs_test_123"
        )
        self.client.force_login(self.lectora)
        respuesta = self.client.post(self.url)
        self.assertRedirects(
            respuesta,
            "https://checkout.stripe.com/c/pay/cs_test_123",
            fetch_redirect_response=False,
        )
        orden = Orden.objects.get()
        self.assertEqual(orden.estado, Orden.Estado.PENDIENTE)
        self.assertEqual(orden.sesion_stripe, "cs_test_123")
        parametros = crear.call_args.kwargs["params"]
        self.assertEqual(
            parametros["line_items"][0]["price_data"]["unit_amount"], 15900
        )
        self.assertEqual(parametros["client_reference_id"], str(orden.id))

    def crear_orden(self):
        return Orden.objects.create(
            comprador=self.lectora,
            libro=self.libro,
            precio="159.00",
            sesion_stripe="cs_test_123",
        )

    def enviar_evento(self, cuerpo, firma):
        return self.client.post(
            reverse("webhook_stripe"),
            cuerpo,
            content_type="application/json",
            headers={"Stripe-Signature": firma},
        )

    def evento_pagado(self):
        return json.dumps(
            {
                "id": "evt_prueba",
                "object": "event",
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "object": "checkout.session",
                        "id": "cs_test_123",
                        "payment_status": "paid",
                    }
                },
            }
        )

    def test_webhook_marca_la_orden_como_pagada(self):
        orden = self.crear_orden()
        cuerpo = self.evento_pagado()
        respuesta = self.enviar_evento(cuerpo, firmar(cuerpo))
        self.assertEqual(respuesta.status_code, 200)
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PAGADA)
        self.assertIsNotNone(orden.fecha_pago)

    def test_webhook_rechaza_firma_falsa(self):
        orden = self.crear_orden()
        cuerpo = self.evento_pagado()
        respuesta = self.enviar_evento(cuerpo, firmar(cuerpo, "whsec_otro"))
        self.assertEqual(respuesta.status_code, 400)
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PENDIENTE)

    def test_webhook_repetido_no_cambia_la_fecha(self):
        orden = self.crear_orden()
        cuerpo = self.evento_pagado()
        self.enviar_evento(cuerpo, firmar(cuerpo))
        orden.refresh_from_db()
        primera_fecha = orden.fecha_pago
        self.enviar_evento(cuerpo, firmar(cuerpo))
        orden.refresh_from_db()
        self.assertEqual(orden.fecha_pago, primera_fecha)

    def test_mis_compras_solo_muestra_las_propias(self):
        self.crear_orden()
        otro = get_user_model().objects.create_user(
            username="otro", email="otro@ejemplo.mx", password="Clave-segura-2026"
        )
        self.client.force_login(otro)
        respuesta = self.client.get(reverse("mis_ordenes"))
        self.assertContains(respuesta, "Todavía no has comprado ningún libro.")
        self.client.force_login(self.lectora)
        respuesta = self.client.get(reverse("mis_ordenes"))
        self.assertContains(respuesta, "Aura")

    def test_detalle_muestra_ya_lo_compraste_solo_si_esta_pagada(self):
        orden = self.crear_orden()
        self.client.force_login(self.lectora)
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, "Comprar")
        self.assertNotContains(respuesta, "Ya lo compraste")
        orden.estado = Orden.Estado.PAGADA
        orden.save()
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, "Ya lo compraste")

    def test_webhook_envia_un_solo_correo_aunque_el_evento_se_repita(self):
        self.crear_orden()
        cuerpo = self.evento_pagado()
        self.enviar_evento(cuerpo, firmar(cuerpo))
        self.enviar_evento(cuerpo, firmar(cuerpo))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["lectora@ejemplo.mx"])
        self.assertIn("Aura", mail.outbox[0].body)

    def evento_de(self, tipo, estado_pago):
        return json.dumps(
            {
                "id": "evt_oxxo",
                "object": "event",
                "type": tipo,
                "data": {
                    "object": {
                        "object": "checkout.session",
                        "id": "cs_test_123",
                        "payment_status": estado_pago,
                    }
                },
            }
        )

    def test_pago_en_oxxo_se_confirma_cuando_llega_el_pago_asincrono(self):
        orden = self.crear_orden()

        # 1. El lector termina el Checkout, pero todavía no paga en la tienda.
        cuerpo = self.evento_de("checkout.session.completed", "unpaid")
        self.enviar_evento(cuerpo, firmar(cuerpo))
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PENDIENTE)
        self.assertEqual(len(mail.outbox), 0)

        # 2. Días después paga en OXXO y Stripe avisa.
        cuerpo = self.evento_de("checkout.session.async_payment_succeeded", "paid")
        self.enviar_evento(cuerpo, firmar(cuerpo))
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PAGADA)
        self.assertIsNotNone(orden.fecha_pago)
        self.assertEqual(len(mail.outbox), 1)


class PruebasCancelarOrdenes(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.lectora = Usuario.objects.create_user(
            username="lectora", email="lectora@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.vendedora = Usuario.objects.create_user(
            username="vendedora",
            email="vendedora@ejemplo.mx",
            password="Clave-segura-2026",
            is_staff=True,
        )
        cls.vendedora.user_permissions.add(
            *Permission.objects.filter(codename__in=["view_orden", "cancelar_ordenes"])
        )
        cls.visor = Usuario.objects.create_user(
            username="visor",
            email="visor@ejemplo.mx",
            password="Clave-segura-2026",
            is_staff=True,
        )
        cls.visor.user_permissions.add(Permission.objects.get(codename="view_orden"))
        for usuario in (cls.vendedora, cls.visor):  # nuevo
            Authenticator.objects.create(  # nuevo
                user=usuario, type=Authenticator.Type.TOTP, data={}  # nuevo
            )  # nuevo
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.url = reverse("admin:ordenes_orden_changelist")

    def crear_orden(self, estado):
        return Orden.objects.create(
            comprador=self.lectora, libro=self.libro, precio="159.00", estado=estado
        )

    def cancelar(self, *ordenes):
        return self.client.post(
            self.url,
            {
                "action": "cancelar_pendientes",
                "_selected_action": [orden.pk for orden in ordenes],
            },
            follow=True,
        )

    def test_con_permiso_cancela_pendientes_y_respeta_las_pagadas(self):
        pendiente = self.crear_orden(Orden.Estado.PENDIENTE)
        pagada = self.crear_orden(Orden.Estado.PAGADA)
        self.client.force_login(self.vendedora)
        respuesta = self.cancelar(pendiente, pagada)
        pendiente.refresh_from_db()
        pagada.refresh_from_db()
        self.assertEqual(pendiente.estado, Orden.Estado.CANCELADA)
        self.assertEqual(pagada.estado, Orden.Estado.PAGADA)
        self.assertContains(respuesta, "Órdenes canceladas: 1.")
        self.assertContains(respuesta, "1 no se cancelaron")

    def test_sin_permiso_no_ve_ni_puede_usar_la_accion(self):
        pendiente = self.crear_orden(Orden.Estado.PENDIENTE)
        self.client.force_login(self.visor)
        pagina = self.client.get(self.url)
        self.assertNotContains(pagina, "cancelar_pendientes")
        self.cancelar(pendiente)
        pendiente.refresh_from_db()
        self.assertEqual(pendiente.estado, Orden.Estado.PENDIENTE)

    def test_mis_compras_muestra_la_orden_cancelada(self):
        self.crear_orden(Orden.Estado.CANCELADA)
        self.client.force_login(self.lectora)
        respuesta = self.client.get(reverse("mis_ordenes"))
        self.assertContains(respuesta, "Cancelada")


class PruebasConsultasMisOrdenes(TestCase):  # nuevo
    @classmethod
    def setUpTestData(cls):
        cls.comprador = get_user_model().objects.create_user(
            username="comprador",
            email="comprador@ejemplo.mx",
            password="Clave-segura-2026",
        )
        for n in range(3):
            libro = Libro.objects.create(
                titulo=f"Libro {n}", autor="Autor", precio="100.00"
            )
            Orden.objects.create(
                comprador=cls.comprador, libro=libro, precio=libro.precio
            )

    def test_mis_compras_con_consultas_fijas(self):
        self.client.force_login(self.comprador)
        with self.assertNumQueries(3):
            respuesta = self.client.get(reverse("mis_ordenes"))
        self.assertContains(respuesta, "Libro 2")


class PruebasHuecosDeSeguridad(TestCase):  # nuevo
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.lector = Usuario.objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.intruso = Usuario.objects.create_user(
            username="intruso", email="intruso@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00"
        )
        cls.orden = Orden.objects.create(
            comprador=cls.lector,
            libro=cls.libro,
            precio=cls.libro.precio,
            estado=Orden.Estado.PAGADA,
            sesion_stripe="cs_test_ajena",
        )

    def test_exito_sin_sesion_va_al_login(self):
        respuesta = self.client.get(reverse("orden_exito"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("account_login"), respuesta["Location"])

    def test_exito_no_muestra_ordenes_ajenas(self):
        self.client.force_login(self.intruso)
        respuesta = self.client.get(
            reverse("orden_exito"), {"session_id": "cs_test_ajena"}
        )
        self.assertNotContains(respuesta, "Pedro Páramo")
        self.assertNotContains(respuesta, "Recibimos tu pago")

    def test_mis_compras_sin_sesion_va_al_login(self):
        respuesta = self.client.get(reverse("mis_ordenes"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("account_login"), respuesta["Location"])

    @patch("ordenes.views.cliente_stripe")
    def test_no_se_puede_comprar_dos_veces_el_mismo_libro(self, cliente_stripe):
        self.client.force_login(self.lector)
        respuesta = self.client.post(reverse("comprar_libro", args=[self.libro.pk]))
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        self.assertEqual(Orden.objects.count(), 1)
        cliente_stripe.assert_not_called()
