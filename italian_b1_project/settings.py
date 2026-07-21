from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


SECRET_KEY = _env("DJANGO_SECRET_KEY", "dev-only-secret-key")
DEBUG = _env("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [
    "leonardc.duckdns.org",
    "84.234.99.120",
    "localhost",
    "127.0.0.1",
]
CSRF_TRUSTED_ORIGINS = [
    "https://leonardc.duckdns.org",
    "http://leonardc.duckdns.org",
    "https://84.234.99.120",
    "http://84.234.99.120",
    "http://84.234.99.120:8000",
    "https://84.234.99.120:8000",
]
USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "mozilla_django_oidc",
    "trainer",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "trainer.middleware.LoginRequiredMiddleware",
]

ROOT_URLCONF = "italian_b1_project.urls"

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
    }
]

WSGI_APPLICATION = "italian_b1_project.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTHENTICATION_BACKENDS = (
    "mozilla_django_oidc.auth.OIDCAuthenticationBackend",
    "django.contrib.auth.backends.ModelBackend",
)

LOGIN_URL = "oidc_authentication_init"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

# Keycloak OIDC (loaded from /opt/keycloak/credentials.env on the server)
OIDC_RP_CLIENT_ID = _env("ITALIANLEARNER_CLIENT_ID", "italianlearner")
OIDC_RP_CLIENT_SECRET = _env("ITALIANLEARNER_CLIENT_SECRET", "")
OIDC_OP_BASE = _env(
    "OIDC_OP_BASE",
    "https://leonardc.duckdns.org/auth/realms/italianlearner",
)
# Browser-facing authorize URL (public HTTPS)
OIDC_OP_AUTHORIZATION_ENDPOINT = f"{OIDC_OP_BASE}/protocol/openid-connect/auth"
# Server-side token/JWKS/userinfo use loopback HTTP to avoid self-signed TLS issues
OIDC_INTERNAL_BASE = _env(
    "OIDC_INTERNAL_BASE",
    "http://127.0.0.1:8080/auth/realms/italianlearner",
)
OIDC_OP_TOKEN_ENDPOINT = f"{OIDC_INTERNAL_BASE}/protocol/openid-connect/token"
OIDC_OP_USER_ENDPOINT = f"{OIDC_INTERNAL_BASE}/protocol/openid-connect/userinfo"
OIDC_OP_JWKS_ENDPOINT = f"{OIDC_INTERNAL_BASE}/protocol/openid-connect/certs"
OIDC_OP_LOGOUT_ENDPOINT = f"{OIDC_OP_BASE}/protocol/openid-connect/logout"
OIDC_RP_SIGN_ALGO = "RS256"
OIDC_RP_SCOPES = "openid profile email"
OIDC_STORE_ID_TOKEN = True
OIDC_VERIFY_SSL = False
ALLOW_LOGOUT_GET_METHOD = True

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = "Lax"
