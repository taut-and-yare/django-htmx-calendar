from pathlib import Path

from tests.settings.cms import *

BASE_DIR = Path(__file__).resolve().parent.parent.parent

DEBUG = True
SECRET_KEY = "django-insecure-sandbox-cms-not-for-production"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "sandbox" / "djangocms" / "db.sqlite3",
    }
}

ROOT_URLCONF = "sandbox.djangocms.urls"

INSTALLED_APPS = INSTALLED_APPS + [
    "django.contrib.messages",
    "sekizai",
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
    "cms.middleware.user.CurrentUserMiddleware",
    "cms.middleware.page.CurrentPageMiddleware",
    "cms.middleware.toolbar.ToolbarMiddleware",
    "cms.middleware.language.LanguageCookieMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "sandbox" / "djangocms" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "sekizai.context_processors.sekizai",
                "cms.context_processors.cms_settings",
                "htmx_calendar.context_processors.calendrier",
            ],
        },
    }
]

LANGUAGE_CODE = "fr"
LANGUAGES = [("fr", "Français")]
CMS_LANGUAGES = {
    1: [
        {
            "code": "fr",
            "name": "Français",
            "public": True,
            "hide_untranslated": False,
            "redirect_on_fallback": True,
        }
    ],
    "default": {
        "public": True,
        "fallbacks": [],
        "hide_untranslated": False,
        "redirect_on_fallback": True,
    },
}

MEDIA_ROOT = BASE_DIR / "sandbox" / "djangocms" / "media"
MEDIA_URL = "/media/"
CALENDRIER_BASE_TEMPLATE = "base.html"
