import sys
from pathlib import Path

from django.contrib.messages import constants as messages
from environs import Env  # nuevo

env = Env()  # nuevo
env.read_env()  # nuevo

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env.str("SECRET_KEY")  # nuevo

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env.bool("DEBUG", default=False)  # nuevo

# config/settings.py
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "web"])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])  # nuevo

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # nuevo
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=False)  # nuevo
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=0)  # nuevo
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=False)  # nuevo
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=False)  # nuevo

ADMIN_URL = env.str("ADMIN_URL", default="admin/")  # nuevo

# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "paginas",
    "cuentas",
    "libros",
    "ordenes",
    "crispy_forms",
    "crispy_bootstrap5",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.discord",
    "allauth.socialaccount.providers.github",
    "allauth.socialaccount.providers.gitlab",
    "allauth.socialaccount.providers.google",
    "allauth.mfa",  # nuevo
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # nuevo
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",  # nuevo
    "cuentas.middleware.ExigirMFAParaStaff",  # nuevo
]

TESTING = "test" in sys.argv  # nuevo

if DEBUG and not TESTING:  # nuevo
    INSTALLED_APPS += ["debug_toolbar"]  # nuevo
    MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")  # nuevo
    DEBUG_TOOLBAR_CONFIG = {"SHOW_TOOLBAR_CALLBACK": lambda request: True}  # nuevo

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASES = {"default": env.dj_db_url("DATABASE_URL")}
CACHES = {"default": env.dj_cache_url("CACHE_URL", default="locmem://")}  # nuevo

if TESTING:  # nuevo
    CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    }  # nuevo


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

PASSWORD_HASHERS = [  # nuevo
    "django.contrib.auth.hashers.Argon2PasswordHasher",  # nuevo: el primero se usa para guardar
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",  # los de abajo solo sirven para verificar
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "es-mx"

TIME_ZONE = "America/Mexico_City"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"  # nuevo
MEDIA_ROOT = BASE_DIR / "media"  # nuevo
STORAGES = {  # nuevo
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},  # nuevo
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },  # nuevo
}  # nuevo

if TESTING:  # nuevo
    STORAGES["staticfiles"][
        "BACKEND"
    ] = "django.contrib.staticfiles.storage.StaticFilesStorage"  # nuevo


# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


AUTH_USER_MODEL = "cuentas.UsuarioPersonalizado"

LOGIN_URL = "account_login"  # nuevo
LOGIN_REDIRECT_URL = "inicio"
LOGOUT_REDIRECT_URL = "inicio"

AUTHENTICATION_BACKENDS = [  # nuevo
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
EMAIL_BACKEND = env.str(  # nuevo
    "EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = env.str("EMAIL_HOST", default="")  # nuevo
EMAIL_PORT = env.int("EMAIL_PORT", default=465)  # nuevo
EMAIL_USE_SSL = env.bool("EMAIL_USE_SSL", default=True)  # nuevo
EMAIL_HOST_USER = env.str("EMAIL_HOST_USER", default="")  # nuevo
EMAIL_HOST_PASSWORD = env.str("EMAIL_HOST_PASSWORD", default="")  # nuevo
EMAIL_TIMEOUT = 10  # nuevo
DEFAULT_FROM_EMAIL = env.str(  # nuevo
    "DEFAULT_FROM_EMAIL", default="Librería <no-responder@localhost>"
)
SERVER_EMAIL = DEFAULT_FROM_EMAIL  # nuevo
EMAIL_SUBJECT_PREFIX = "[Librería] "  # nuevo
ADMINS = [
    ("Administración", correo) for correo in env.list("ADMINS", default=[])
]  # nuevo

ACCOUNT_LOGIN_METHODS = {"email"}  # nuevo
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]  # nuevo
ACCOUNT_SESSION_REMEMBER = True  # nuevo
MESSAGE_TAGS = {messages.ERROR: "danger"}


def llaves_sociales(prefijo):  # nuevo
    """Llaves de un proveedor leídas del entorno; lista vacía si no están."""
    client_id = env.str(f"{prefijo}_CLIENT_ID", default="")
    if not client_id:
        return []
    return [{"client_id": client_id, "secret": env.str(f"{prefijo}_SECRET")}]


SOCIALACCOUNT_PROVIDERS = {
    "discord": {"APPS": llaves_sociales("DISCORD")},
    "github": {"APPS": llaves_sociales("GITHUB")},
    "gitlab": {"APPS": llaves_sociales("GITLAB")},
    "google": {
        "APPS": llaves_sociales("GOOGLE"),
        "AUTH_PARAMS": {"prompt": "select_account"},
    },
}

CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"

ACCOUNT_EMAIL_SUBJECT_PREFIX = "[Librería] "
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = True
ACCOUNT_EMAIL_NOTIFICATIONS = True
ALLAUTH_TRUSTED_PROXY_COUNT = env.int("ALLAUTH_TRUSTED_PROXY_COUNT", default=0)  # nuevo
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]  # nuevo
MFA_TOTP_ISSUER = "Librería"  # nuevo: el nombre que aparece en la app de autenticación


STRIPE_SECRET_KEY = env.str("STRIPE_SECRET_KEY", default="")
STRIPE_WEBHOOK_SECRET = env.str("STRIPE_WEBHOOK_SECRET", default="")
