import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("SPECIMENFLOW_SECRET")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set SPECIMENFLOW_SECRET to a securely generated value.")
DEBUG = os.environ.get("SPECIMENFLOW_DEBUG") == "1"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "backend", "testserver"]
ROOT_URLCONF = "logistics.urls"
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "rest_framework", "drf_spectacular", "logistics",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
                         "NAME": os.environ.get("SPECIMENFLOW_DB", str(BASE_DIR / "specimenflow.db")),
                         "OPTIONS": {"timeout": 15, "transaction_mode": "IMMEDIATE"}}}
if os.environ.get("POSTGRES_HOST"):
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql", "HOST": os.environ["POSTGRES_HOST"],
        "PORT": os.environ.get("POSTGRES_PORT", "5432"), "NAME": "specimenflow",
        "USER": "specimenflow", "PASSWORD": os.environ["POSTGRES_PASSWORD"],
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
SESSION_COOKIE_SECURE = os.environ.get("SPECIMENFLOW_HTTPS") == "1"
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
CSRF_TRUSTED_ORIGINS = [origin for origin in os.environ.get("SPECIMENFLOW_CSRF_ORIGINS", "http://127.0.0.1:5190,http://localhost:5190").split(",") if origin]
SESSION_COOKIE_AGE = 7200
SECURE_CONTENT_TYPE_NOSNIFF = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 131072
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}
SPECTACULAR_SETTINGS = {"TITLE": "SpecimenFlow AI", "VERSION": "1.0"}
