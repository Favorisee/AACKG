"""Réglages de DÉVELOPPEMENT (poste de travail) : python manage.py runserver"""
from .base import *  # noqa: F401,F403

DEBUG = True
SECRET_KEY = "dev-seulement"   # jamais utilisée en production
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",  # noqa: F405
    }
}
