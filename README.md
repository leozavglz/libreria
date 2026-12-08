# Librería

Proyecto del curso de Django con PostgreSQL y Docker Compose. Se puede entrar con correo y contraseña, o con GitHub, GitLab, Discord y Google.

## Cómo correrlo

Necesitas Git y Docker Desktop.

```bash
git clone https://github.com/leozavglz/libreria.git
cd libreria
cp .env.ejemplo .env
```

Genera una clave secreta y pégala en el `.env`, después de `SECRET_KEY=`:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

Levanta todo y crea las tablas de la base de datos (la primera vez la base está vacía, así que este paso es necesario):

```bash
docker compose up -d --build
docker compose exec web python manage.py migrate
```

Abre http://127.0.0.1:8000

Para entrar al admin, crea un superusuario:

```bash
docker compose exec web python manage.py createsuperuser
```

## Notas

- Si cambias algo en el `.env`, corre `docker compose up -d` para que se aplique.
- Si ya tienes otro proyecto en el puerto 8000, agrega `PUERTO=8001` al `.env`.
- La carpeta donde clones define el nombre del proyecto de Compose y su base de datos, así que no uses el mismo nombre para dos copias.
- Define `POSTGRES_PASSWORD` antes del primer `docker compose up`. Si la cambias después, la base que ya existe sigue con la anterior.
- Los botones de GitHub, GitLab, Discord y Google solo aparecen si pones sus llaves (`GITHUB_CLIENT_ID` y `GITHUB_SECRET`, etc.) en el `.env`. La URL de retorno de cada proveedor es `http://127.0.0.1:8000/cuentas/<proveedor>/login/callback/`.

## Pruebas

```bash
docker compose exec web python manage.py test
```