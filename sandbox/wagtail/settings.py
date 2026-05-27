from pathlib import Path

from tests.settings.wagtail import *

BASE_DIR = Path(__file__).resolve().parent.parent.parent

DEBUG = True
SECRET_KEY = "django-insecure-sandbox-wagtail-not-for-production"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "sandbox" / "wagtail" / "db.sqlite3",
    }
}

ROOT_URLCONF = "sandbox.wagtail.urls"

INSTALLED_APPS = INSTALLED_APPS + [
    "django.contrib.messages",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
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
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "sandbox" / "wagtail" / "templates"],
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

MEDIA_ROOT = BASE_DIR / "sandbox" / "wagtail" / "media"
MEDIA_URL = "/media/"
WAGTAIL_SITE_NAME = "django-htmx-calendar Wagtail Sandbox"
WAGTAILADMIN_BASE_URL = "http://localhost:8000"
CALENDRIER_BASE_TEMPLATE = "base.html"
