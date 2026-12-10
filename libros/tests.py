# libros/tests.py
import io
import os
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.http import urlencode
from PIL import Image
from django.core.management import call_command

from ordenes.models import Orden  # nuevo

from .models import Libro, Resena


class PruebasLibros(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.lectora = get_user_model().objects.create_user(
            username="lectora", email="lectora@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00"
        )
        cls.resena = Resena.objects.create(
            libro=cls.libro,
            autor=cls.lectora,
            calificacion=5,
            comentario="Una obra maestra.",
        )

    def test_libro(self):
        self.assertEqual(str(self.libro), "Pedro Páramo")
        self.assertEqual(self.libro.autor, "Juan Rulfo")
        self.assertEqual(str(self.libro.precio), "189.00")
        self.assertEqual(self.libro.calificacion_promedio(), 5)

    def test_lista_libros(self):
        respuesta = self.client.get(reverse("lista_libros"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Pedro Páramo")
        self.assertTemplateUsed(respuesta, "libros/lista_libros.html")

    def test_lista_muestra_promedio_en_una_consulta(self):
        with self.assertNumQueries(1):
            respuesta = self.client.get(reverse("lista_libros"))
        self.assertContains(respuesta, "★ 5.0")

    def test_detalle_libro(self):
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Juan Rulfo")
        self.assertContains(respuesta, "Una obra maestra.")
        self.assertContains(respuesta, "Inicia sesión")
        self.assertTemplateUsed(respuesta, "libros/detalle_libro.html")

    def test_libro_inexistente(self):
        respuesta = self.client.get("/libros/12345678-1234-1234-1234-123456789012/")
        self.assertEqual(respuesta.status_code, 404)

    def test_libro_sin_portada_usa_imagen_generica(self):
        respuesta = self.client.get(reverse("lista_libros"))
        self.assertContains(respuesta, "img/sin-portada.svg")
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, "img/sin-portada.svg")

    def setUp(self):  # nuevo
        cache.clear()  # nuevo


class PruebasResenas(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.lector = get_user_model().objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.url = reverse("nueva_resena", args=[cls.libro.pk])
        cls.datos = {"calificacion": "4", "comentario": "Breve y extraña."}

    def test_sin_sesion_redirige_al_login(self):
        respuesta = self.client.post(self.url, self.datos)
        url_login = f"{reverse('account_login')}?{urlencode({'next': self.url})}"
        self.assertRedirects(respuesta, url_login)
        self.assertEqual(Resena.objects.count(), 0)

    def test_publicar_resena(self):
        self.client.force_login(self.lector)
        respuesta = self.client.post(self.url, self.datos)
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        resena = Resena.objects.get()
        self.assertEqual(resena.autor, self.lector)
        self.assertEqual(resena.libro, self.libro)
        self.assertEqual(resena.calificacion, 4)

    def test_solo_una_resena_por_lector(self):
        self.client.force_login(self.lector)
        self.client.post(self.url, self.datos)
        respuesta = self.client.post(self.url, self.datos)
        self.assertContains(respuesta, "Ya escribiste una reseña de este libro.")
        self.assertContains(respuesta, "(1 reseña)")
        self.assertEqual(Resena.objects.count(), 1)

    def test_get_no_permitido(self):
        self.client.force_login(self.lector)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 405)


class PruebasEdicionResena(TestCase):
    @classmethod
    def setUpTestData(cls):
        usuarios = get_user_model().objects
        cls.autor = usuarios.create_user(
            username="autor", email="autor@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.otro = usuarios.create_user(
            username="otro", email="otro@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.resena = Resena.objects.create(
            libro=cls.libro, autor=cls.autor, calificacion=3, comentario="Regular."
        )
        cls.url = reverse("editar_resena", args=[cls.resena.pk])
        cls.datos = {"calificacion": "5", "comentario": "La releí y mejoró."}

    def test_sin_sesion_redirige_al_login(self):
        respuesta = self.client.post(self.url, self.datos)
        url_login = f"{reverse('account_login')}?{urlencode({'next': self.url})}"
        self.assertRedirects(respuesta, url_login)

    def test_otro_usuario_recibe_403_y_no_cambia_nada(self):
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, self.datos).status_code, 403)
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.calificacion, 3)

    def test_autor_edita_su_resena(self):
        self.client.force_login(self.autor)
        respuesta = self.client.post(self.url, self.datos)
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.calificacion, 5)
        self.assertEqual(self.resena.comentario, "La releí y mejoró.")


class PruebasRestriccionResena(TestCase):
    def test_la_base_rechaza_dos_resenas_del_mismo_lector(self):
        lector = get_user_model().objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )
        libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        Resena.objects.create(
            libro=libro, autor=lector, calificacion=4, comentario="Primera."
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Resena.objects.create(
                    libro=libro, autor=lector, calificacion=5, comentario="Segunda."
                )
        self.assertEqual(Resena.objects.count(), 1)


MEDIA_DE_PRUEBA = tempfile.mkdtemp()


def imagen_de_prueba(nombre="portada.jpg"):
    archivo = io.BytesIO()
    Image.new("RGB", (40, 60), "brown").save(archivo, "JPEG")
    return SimpleUploadedFile(nombre, archivo.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=MEDIA_DE_PRUEBA)
class PruebasPortadas(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.empleada = Usuario.objects.create_user(
            username="empleada",
            email="empleada@ejemplo.mx",
            password="Clave-segura-2026",
        )
        catalogo = Group.objects.create(name="Catálogo")
        catalogo.permissions.add(
            *Permission.objects.filter(
                codename__in=["add_libro", "change_libro", "view_libro"]
            )
        )
        cls.empleada.groups.add(catalogo)
        cls.lector = Usuario.objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.url = reverse("nuevo_libro")
        cls.datos = {
            "titulo": "Balún Canán",
            "autor": "Rosario Castellanos",
            "precio": "199.00",
        }

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_DE_PRUEBA, ignore_errors=True)

    def test_sin_permiso_no_agrega_libros(self):
        self.client.force_login(self.lector)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 403)

    def test_agregar_libro_con_portada(self):
        self.client.force_login(self.empleada)
        respuesta = self.client.post(
            self.url, {**self.datos, "portada": imagen_de_prueba()}
        )
        libro = Libro.objects.get(titulo="Balún Canán")
        self.assertRedirects(respuesta, libro.get_absolute_url())
        self.assertTrue(libro.portada.name.startswith("portadas/"))
        respuesta = self.client.get(libro.get_absolute_url())
        self.assertContains(respuesta, libro.portada.url)

    def test_rechaza_archivo_que_no_es_imagen(self):
        self.client.force_login(self.empleada)
        falsa = SimpleUploadedFile(
            "falsa.jpg", b"esto no es una imagen", content_type="image/jpeg"
        )
        respuesta = self.client.post(self.url, {**self.datos, "portada": falsa})
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Libro.objects.exists())

    def test_rechaza_portada_muy_grande(self):
        self.client.force_login(self.empleada)
        archivo = io.BytesIO()
        ruido = Image.frombytes("RGB", (1000, 1000), os.urandom(1000 * 1000 * 3))
        ruido.save(archivo, "PNG")
        grande = SimpleUploadedFile(
            "grande.png", archivo.getvalue(), content_type="image/png"
        )
        respuesta = self.client.post(self.url, {**self.datos, "portada": grande})
        self.assertContains(respuesta, "La portada no puede pesar más de 2 MB.")

    def test_agregar_libro_con_muestra_pdf(self):
        self.client.force_login(self.empleada)
        pdf = SimpleUploadedFile(
            "capitulo.pdf",
            b"%PDF-1.4\n%contenido de prueba",
            content_type="application/pdf",
        )
        self.client.post(self.url, {**self.datos, "muestra": pdf})
        libro = Libro.objects.get(titulo="Balún Canán")
        self.assertTrue(libro.muestra.name.startswith("muestras/"))
        respuesta = self.client.get(libro.get_absolute_url())
        self.assertContains(respuesta, libro.muestra.url)

    def test_rechaza_muestra_con_otra_extension(self):
        self.client.force_login(self.empleada)
        texto = SimpleUploadedFile(
            "capitulo.txt", b"%PDF-1.4", content_type="text/plain"
        )
        respuesta = self.client.post(self.url, {**self.datos, "muestra": texto})
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Libro.objects.exists())

    def test_rechaza_pdf_falso_aunque_la_extension_sea_pdf(self):
        self.client.force_login(self.empleada)
        falso = SimpleUploadedFile(
            "capitulo.pdf", b"esto no es un pdf", content_type="application/pdf"
        )
        respuesta = self.client.post(self.url, {**self.datos, "muestra": falso})
        self.assertContains(respuesta, "El archivo no es un PDF válido.")
        self.assertFalse(Libro.objects.exists())

    def test_sin_permiso_no_edita_libros(self):
        libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        url = reverse("editar_libro", args=[libro.pk])
        self.client.force_login(self.lector)
        self.assertEqual(self.client.get(url).status_code, 403)
        datos = {"titulo": "Otro", "autor": "Alguien", "precio": "1.00"}
        self.assertEqual(self.client.post(url, datos).status_code, 403)
        libro.refresh_from_db()
        self.assertEqual(libro.titulo, "Aura")

    def test_editar_libro_cambia_los_datos(self):
        libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        url = reverse("editar_libro", args=[libro.pk])
        self.client.force_login(self.empleada)
        datos = {
            "titulo": "Aura (nueva edición)",
            "autor": "Carlos Fuentes",
            "precio": "175.00",
        }
        respuesta = self.client.post(url, datos)
        self.assertRedirects(respuesta, libro.get_absolute_url())
        libro.refresh_from_db()
        self.assertEqual(libro.titulo, "Aura (nueva edición)")
        self.assertEqual(str(libro.precio), "175.00")

    def test_cambiar_la_portada_no_borra_el_archivo_anterior(self):
        libro = Libro.objects.create(
            titulo="Aura",
            autor="Carlos Fuentes",
            precio="159.00",
            portada=imagen_de_prueba("vieja.jpg"),
        )
        ruta_vieja = libro.portada.path
        url = reverse("editar_libro", args=[libro.pk])
        self.client.force_login(self.empleada)
        datos = {
            "titulo": "Aura",
            "autor": "Carlos Fuentes",
            "precio": "159.00",
            "portada": imagen_de_prueba("nueva.jpg"),
        }
        self.client.post(url, datos)
        libro.refresh_from_db()
        self.assertNotEqual(libro.portada.path, ruta_vieja)
        self.assertTrue(os.path.exists(ruta_vieja))


class PruebasPermisos(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.autora = Usuario.objects.create_user(
            username="autora", email="autora@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.otro = Usuario.objects.create_user(
            username="otro", email="otro@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.moderadora = Usuario.objects.create_user(
            username="moderadora",
            email="moderadora@ejemplo.mx",
            password="Clave-segura-2026",
        )
        cls.moderadora.user_permissions.add(
            Permission.objects.get(codename="moderar_resenas")
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.resena = Resena.objects.create(
            libro=cls.libro,
            autor=cls.autora,
            calificacion=4,
            comentario="Breve y extraña.",
        )
        cls.url = reverse("eliminar_resena", args=[cls.resena.pk])

    def test_anonimo_va_al_login(self):
        respuesta = self.client.get(reverse("nuevo_libro"))
        url_login = (
            f"{reverse('account_login')}?{urlencode({'next': reverse('nuevo_libro')})}"
        )
        self.assertRedirects(respuesta, url_login)

    def test_permiso_propio(self):
        self.assertTrue(self.moderadora.has_perm("libros.moderar_resenas"))
        self.assertFalse(self.otro.has_perm("libros.moderar_resenas"))

    def test_otro_lector_no_ve_ni_puede_eliminar(self):
        self.client.force_login(self.otro)
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertNotContains(respuesta, self.url)
        respuesta = self.client.post(self.url)
        self.assertEqual(respuesta.status_code, 403)
        self.assertTemplateUsed(respuesta, "403.html")
        self.assertTrue(Resena.objects.exists())

    def test_la_autora_elimina_su_resena(self):
        self.client.force_login(self.autora)
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, self.url)
        respuesta = self.client.post(self.url, follow=True)
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        self.assertContains(respuesta, "Se eliminó la reseña.")
        self.assertFalse(Resena.objects.exists())

    def test_la_moderadora_elimina_cualquier_resena(self):
        self.client.force_login(self.moderadora)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "Breve y extraña.")
        self.client.post(self.url)
        self.assertFalse(Resena.objects.exists())


class PruebasEliminarLibro(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.encargada = Usuario.objects.create_user(
            username="encargada",
            email="encargada@ejemplo.mx",
            password="Clave-segura-2026",
        )
        cls.encargada.user_permissions.add(
            Permission.objects.get(codename="delete_libro")
        )
        cls.lector = Usuario.objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        Resena.objects.create(
            libro=cls.libro,
            autor=cls.lector,
            calificacion=4,
            comentario="Breve y extraña.",
        )
        cls.url = reverse("eliminar_libro", args=[cls.libro.pk])

    def test_sin_sesion_va_al_login(self):
        respuesta = self.client.get(self.url)
        url_login = f"{reverse('account_login')}?{urlencode({'next': self.url})}"
        self.assertRedirects(respuesta, url_login)

    def test_sin_permiso_no_puede_eliminar(self):
        self.client.force_login(self.lector)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.assertTrue(Libro.objects.exists())

    def test_la_confirmacion_avisa_de_las_resenas(self):
        self.client.force_login(self.encargada)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "sus 1 reseña.")

    def test_eliminar_libro_borra_tambien_sus_resenas(self):
        self.client.force_login(self.encargada)
        respuesta = self.client.post(self.url, follow=True)
        self.assertRedirects(respuesta, reverse("lista_libros"))
        self.assertContains(respuesta, "Se eliminó el libro.")
        self.assertFalse(Libro.objects.exists())
        self.assertFalse(Resena.objects.exists())

    def test_el_boton_solo_aparece_con_permiso(self):
        self.client.force_login(self.encargada)
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, self.url)
        self.client.force_login(self.lector)
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertNotContains(respuesta, self.url)

    def test_no_se_puede_eliminar_un_libro_con_compras(self):  # nuevo
        Orden.objects.create(  # nuevo
            comprador=self.lector, libro=self.libro, precio="159.00"  # nuevo
        )  # nuevo
        self.client.force_login(self.encargada)  # nuevo
        respuesta = self.client.post(self.url, follow=True)  # nuevo
        self.assertRedirects(respuesta, self.libro.get_absolute_url())  # nuevo
        self.assertContains(respuesta, "ya tiene compras registradas")  # nuevo
        self.assertTrue(Libro.objects.exists())  # nuevo
        self.assertTrue(Resena.objects.exists())  # nuevo


class PruebasResenasPorRol(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.autora = Usuario.objects.create_user(
            username="autora", email="autora@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.moderadora = Usuario.objects.create_user(
            username="moderadora",
            email="moderadora@ejemplo.mx",
            password="Clave-segura-2026",
        )
        cls.moderadora.user_permissions.add(
            Permission.objects.get(codename="moderar_resenas")
        )
        cls.otro = Usuario.objects.create_user(
            username="otro", email="otro@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.resena = Resena.objects.create(
            libro=cls.libro,
            autor=cls.autora,
            calificacion=3,
            comentario="Regular.",
        )
        cls.url_editar = reverse("editar_resena", args=[cls.resena.pk])
        cls.url_eliminar = reverse("eliminar_resena", args=[cls.resena.pk])
        cls.datos = {"calificacion": "5", "comentario": "Editada."}

    def test_la_autora_puede_editar(self):
        self.client.force_login(self.autora)
        respuesta = self.client.post(self.url_editar, self.datos)
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.comentario, "Editada.")

    def test_la_autora_puede_eliminar(self):
        self.client.force_login(self.autora)
        self.client.post(self.url_eliminar)
        self.assertFalse(Resena.objects.exists())

    def test_la_moderadora_no_puede_editar(self):
        self.client.force_login(self.moderadora)
        self.assertEqual(self.client.get(self.url_editar).status_code, 403)
        self.assertEqual(self.client.post(self.url_editar, self.datos).status_code, 403)
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.comentario, "Regular.")

    def test_la_moderadora_solo_ve_el_boton_de_eliminar(self):
        self.client.force_login(self.moderadora)
        respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, self.url_eliminar)
        self.assertNotContains(respuesta, self.url_editar)

    def test_otro_lector_no_puede_editar_ni_eliminar(self):
        self.client.force_login(self.otro)
        self.assertEqual(self.client.post(self.url_editar, self.datos).status_code, 403)
        self.assertEqual(self.client.post(self.url_eliminar).status_code, 403)
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.comentario, "Regular.")
        self.assertTrue(Resena.objects.exists())


class PruebasCrearGrupos(TestCase):
    def correr(self):
        salida = io.StringIO()
        call_command("crear_grupos", stdout=salida)
        return salida.getvalue()

    def test_crea_los_grupos_con_sus_permisos(self):
        self.correr()
        catalogo = Group.objects.get(name="Catálogo")
        self.assertEqual(
            set(catalogo.permissions.values_list("codename", flat=True)),
            {"add_libro", "change_libro", "delete_libro", "view_libro"},
        )
        moderacion = Group.objects.get(name="Moderación")
        self.assertEqual(
            set(moderacion.permissions.values_list("codename", flat=True)),
            {"moderar_resenas"},
        )

    def test_se_puede_correr_varias_veces(self):
        self.assertIn("Creado: Catálogo", self.correr())
        self.assertIn("Actualizado: Catálogo", self.correr())
        self.assertEqual(Group.objects.count(), 3)

    def test_corrige_permisos_de_mas(self):
        self.correr()
        moderacion = Group.objects.get(name="Moderación")
        moderacion.permissions.add(Permission.objects.get(codename="delete_libro"))
        self.correr()
        self.assertEqual(moderacion.permissions.count(), 1)

    def test_ventas_puede_ver_y_cancelar_ordenes(self):
        self.correr()
        ventas = Group.objects.get(name="Ventas")
        self.assertEqual(
            set(ventas.permissions.values_list("codename", flat=True)),
            {"view_orden", "cancelar_ordenes"},
        )


class PruebasBusqueda(TestCase):  # nuevo
    @classmethod
    def setUpTestData(cls):
        Libro.objects.create(titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00")
        Libro.objects.create(titulo="Aura", autor="Carlos Fuentes", precio="159.00")
        cls.url = reverse("busqueda")

    def buscar(self, consulta):
        return self.client.get(self.url, {"q": consulta})

    def test_por_titulo_sin_acentos_ni_mayusculas(self):
        respuesta = self.buscar("PARAMO")
        self.assertContains(respuesta, "Pedro Páramo")
        self.assertNotContains(respuesta, "Aura")

    def test_por_autor(self):
        respuesta = self.buscar("fuentes")
        self.assertContains(respuesta, "Aura")
        self.assertNotContains(respuesta, "Pedro Páramo")

    def test_sin_resultados(self):
        respuesta = self.buscar("Cervantes")
        self.assertContains(respuesta, "No encontramos libros con «Cervantes»")

    def test_consulta_vacia(self):
        respuesta = self.buscar("   ")
        self.assertContains(respuesta, "Escribe parte del título o del autor")
        self.assertEqual(len(respuesta.context["libros"]), 0)

    def test_la_consulta_se_escapa(self):
        respuesta = self.buscar("<b>hola</b>")
        self.assertContains(respuesta, "&lt;b&gt;hola&lt;/b&gt;")
        self.assertNotContains(respuesta, "<b>hola</b>")

    def test_precio_maximo_sin_texto_filtra_por_precio(self):  # nuevo
        respuesta = self.client.get(self.url, {"q": "", "max": "170"})  # nuevo
        self.assertContains(respuesta, "Aura")  # nuevo
        self.assertNotContains(respuesta, "Pedro Páramo")  # nuevo

    def test_precio_maximo_se_combina_con_el_texto(self):  # cambia
        respuesta = self.client.get(self.url, {"q": "aura", "max": "170"})
        self.assertContains(respuesta, "Aura")
        respuesta = self.client.get(self.url, {"q": "paramo", "max": "170"})
        self.assertNotContains(respuesta, "Pedro Páramo")

    def test_precio_maximo_invalido_se_ignora(self):  # cambia
        for valor in ["abc", "NaN", "Infinity", "-5", ""]:
            with self.subTest(valor=valor):
                respuesta = self.client.get(self.url, {"q": "paramo", "max": valor})
                self.assertContains(respuesta, "Pedro Páramo")
        respuesta = self.client.get(self.url, {"max": "abc"})
        self.assertContains(respuesta, "Escribe parte del título o del autor")

    def test_el_buscador_tiene_boton_para_enviar(self):
        respuesta = self.buscar("aura")
        self.assertContains(respuesta, 'type="submit">Buscar</button>')

    def test_resultados_con_estrellas_en_dos_consultas(self):  # nuevo
        lector = get_user_model().objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )
        Resena.objects.create(
            libro=Libro.objects.get(titulo="Aura"),
            autor=lector,
            calificacion=4,
            comentario="Breve.",
        )
        with self.assertNumQueries(2):
            respuesta = self.buscar("aura")
        self.assertContains(respuesta, "★ 4.0")


class PruebasPaginacionBusqueda(TestCase):
    @classmethod
    def setUpTestData(cls):
        for numero in range(1, 13):
            Libro.objects.create(
                titulo=f"Novela {numero:02d}", autor="Autora Prueba", precio="100.00"
            )
        cls.url = reverse("busqueda")

    def test_la_primera_pagina_trae_diez_y_enlaza_con_la_consulta(self):
        respuesta = self.client.get(self.url, {"q": "novela"})
        self.assertEqual(len(respuesta.context["libros"]), 10)
        self.assertContains(respuesta, "Página 1 de 2")
        self.assertContains(respuesta, "?q=novela&page=2")  # cambia

    def test_la_segunda_pagina_conserva_la_consulta(self):
        respuesta = self.client.get(self.url, {"q": "novela", "page": 2})
        self.assertEqual(len(respuesta.context["libros"]), 2)
        self.assertContains(respuesta, "Página 2 de 2")
        self.assertContains(respuesta, "?q=novela&page=1")  # cambia

    def test_el_enlace_codifica_las_consultas_con_espacios(self):
        respuesta = self.client.get(self.url, {"q": "autora prueba"})
        self.assertContains(respuesta, "?q=autora+prueba&page=2")  # cambia

    def test_los_enlaces_conservan_el_precio_maximo(self):  # nuevo
        respuesta = self.client.get(self.url, {"q": "novela", "max": "150"})  # nuevo
        self.assertContains(respuesta, "?q=novela&amp;max=150&page=2")  # nuevo


class PruebasBusquedaEnResenas(TestCase):  # nuevo
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        lectores = [
            Usuario.objects.create_user(
                username=f"lector{n}",
                email=f"lector{n}@ejemplo.mx",
                password="Clave-segura-2026",
            )
            for n in range(2)
        ]
        aura = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        Libro.objects.create(titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00")
        for lector in lectores:
            Resena.objects.create(
                libro=aura,
                autor=lector,
                calificacion=4,
                comentario="Una historia inquietante y extraña.",
            )
        cls.url = reverse("busqueda")

    def test_encuentra_el_libro_por_el_texto_de_una_resena(self):
        respuesta = self.client.get(self.url, {"q": "INQUIETANTE"})
        self.assertContains(respuesta, "Aura")
        self.assertNotContains(respuesta, "Pedro Páramo")

    def test_ignora_acentos_en_las_resenas(self):
        respuesta = self.client.get(self.url, {"q": "extrana"})
        self.assertContains(respuesta, "Aura")

    def test_un_libro_con_varias_resenas_que_coinciden_sale_una_sola_vez(self):
        respuesta = self.client.get(self.url, {"q": "historia"})
        self.assertEqual(len(respuesta.context["libros"]), 1)


class PruebasTextoCompleto(TestCase):  # nuevo
    @classmethod
    def setUpTestData(cls):
        Libro.objects.create(
            titulo="El laberinto de la soledad", autor="Octavio Paz", precio="220.00"
        )
        Libro.objects.create(titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00")
        Libro.objects.create(titulo="Paz", autor="Autor Uno", precio="100.00")
        Libro.objects.create(titulo="Otra obra", autor="Octavio Paz", precio="90.00")
        cls.url = reverse("busqueda")

    def titulos(self, consulta):
        respuesta = self.client.get(self.url, {"q": consulta})
        return [libro.titulo for libro in respuesta.context["libros"]]

    def test_las_palabras_pueden_ir_en_otro_orden(self):
        for consulta in ["laberinto soledad", "soledad laberinto"]:
            with self.subTest(consulta=consulta):
                self.assertEqual(self.titulos(consulta), ["El laberinto de la soledad"])

    def test_el_titulo_pesa_mas_que_el_autor(self):
        self.assertEqual(
            self.titulos("paz"), ["Paz", "El laberinto de la soledad", "Otra obra"]
        )

    def test_las_palabras_incompletas_no_coinciden(self):
        self.assertEqual(self.titulos("lab"), [])


class PruebasRendimiento(TestCase):  # nuevo
    @classmethod
    def setUpTestData(cls):
        cls.libro = Libro.objects.create(
            titulo="Pedro Páramo", autor="Juan Rulfo", precio="189.00"
        )
        for n in range(5):
            lector = get_user_model().objects.create_user(
                username=f"lector{n}",
                email=f"lector{n}@ejemplo.mx",
                password="Clave-segura-2026",
            )
            Resena.objects.create(
                libro=cls.libro,
                autor=lector,
                calificacion=4,
                comentario="Muy bueno.",
            )

    def setUp(self):
        cache.clear()

    def test_detalle_con_consultas_fijas(self):
        with self.assertNumQueries(3):
            respuesta = self.client.get(self.libro.get_absolute_url())
        self.assertContains(respuesta, "lector4")

    def test_lista_con_promedio_en_una_consulta(self):
        with self.assertNumQueries(1):
            respuesta = self.client.get(reverse("lista_libros"))
        self.assertContains(respuesta, "★ 4.0")

    def test_la_lista_sale_de_la_cache(self):
        self.client.get(reverse("lista_libros"))
        Libro.objects.create(titulo="Aura", autor="Carlos Fuentes", precio="159.00")
        with self.assertNumQueries(0):
            respuesta = self.client.get(reverse("lista_libros"))
        self.assertNotContains(respuesta, "Aura")
        cache.clear()
        self.assertContains(self.client.get(reverse("lista_libros")), "Aura")


class PruebasInvalidarCache(TestCase):  # nuevo
    @classmethod
    def setUpTestData(cls):
        cls.lector = get_user_model().objects.create_user(
            username="lector", email="lector@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.editor = get_user_model().objects.create_user(
            username="editor", email="editor@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.editor.user_permissions.add(Permission.objects.get(codename="add_libro"))
        cls.lista = reverse("lista_libros")

    def setUp(self):
        cache.clear()

    def test_libro_nuevo_aparece_sin_esperar(self):
        self.client.get(self.lista)
        self.client.force_login(self.editor)
        self.client.post(
            reverse("nuevo_libro"),
            {"titulo": "Aura", "autor": "Carlos Fuentes", "precio": "159.00"},
        )
        self.assertContains(self.client.get(self.lista), "Aura")

    def test_resena_nueva_aparece_sin_esperar(self):
        libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        self.client.get(self.lista)
        self.client.force_login(self.lector)
        self.client.post(
            reverse("nueva_resena", args=[libro.pk]),
            {"calificacion": "4", "comentario": "Muy bueno."},
        )
        self.assertContains(self.client.get(self.lista), "★ 4.0")


class PruebasMiniatura(TestCase):  # nuevo
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, True)

    def test_se_genera_la_miniatura_al_guardar_y_se_quita_con_la_portada(self):
        with override_settings(MEDIA_ROOT=self.media):
            buffer = io.BytesIO()
            Image.new("RGB", (800, 1200), "red").save(buffer, "PNG")
            libro = Libro.objects.create(
                titulo="Aura",
                autor="Carlos Fuentes",
                precio="159.00",
                portada=SimpleUploadedFile(
                    "aura.png", buffer.getvalue(), content_type="image/png"
                ),
            )
            self.assertTrue(libro.miniatura)
            self.assertLessEqual(libro.miniatura.width, 80)
            self.assertLessEqual(libro.miniatura.height, 120)
            self.assertLess(libro.miniatura.size, libro.portada.size)

            libro.portada = ""
            libro.save()
            self.assertFalse(libro.miniatura)
