from pathlib import Path

from tests.settings.base import *

BASE_DIR = Path(__file__).resolve().parent.parent.parent

DEBUG = True
SECRET_KEY = "django-insecure-sandbox-plain-not-for-production"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "sandbox" / "plain" / "db.sqlite3",
    }
}

ROOT_URLCONF = "sandbox.plain.urls"

INSTALLED_APPS = INSTALLED_APPS + [
    "django.contrib.messages",
    "sandbox",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.contrib.sites.middleware.CurrentSiteMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "sandbox" / "plain" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "htmx_calendar.context_processors.calendrier",
            ],
        },
    }
]

MEDIA_ROOT = BASE_DIR / "sandbox" / "plain" / "media"
MEDIA_URL = "/media/"
CALENDRIER_BASE_TEMPLATE = "base.html"
