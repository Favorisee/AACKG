"""
Réglages COMMUNS à tous les environnements (séance 10 : base / dev / prod).

- dev.py  : poste de développement (DEBUG, SQLite, clé fixe)
- prod.py : serveur (DEBUG=False, PostgreSQL, secrets dans l'environnement)

Ici : tout ce qui ne change pas (applications, gabarits, langue, fuseau...).
"""

from pathlib import Path

# config/settings/base.py -> parents[0]=settings, [1]=config, [2]=racine du projet
BASE_DIR = Path(__file__).resolve().parents[2]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "graphe",        # séances 3 à 6 : le graphe de connaissances
    "experiences",   # séances 7 et 8 : moteur d'expériences et résultats
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",   # protection CSRF : ne jamais retirer
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # templates/ à la racine : 404.html, 500.html, registration/login.html
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",   # fournit {{ user }} et {{ perms }}
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Mots de passe : 10 caractères minimum (séance 9)
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Connexion / déconnexion (séance 9) : on utilise les NOMS d'adresses, jamais d'adresse écrite en dur
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "graphe:accueil"
LOGOUT_REDIRECT_URL = "graphe:accueil"

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Douala"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
# collectstatic copie ici les fichiers servis par Nginx en production (séance 10)
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
