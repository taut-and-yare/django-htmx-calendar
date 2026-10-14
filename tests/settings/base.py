from pathlib import Path

SECRET_KEY = "django-insecure-test-secret-key-for-calendrier-tests"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.admin",
    "django.contrib.sessions",
    "django.contrib.sites",
    "django.contrib.staticfiles",
    "crispy_forms",
    "crispy_bootstrap5",
    "recurrence",
    "htmx_calendar",
]

SITE_ID = 1
ROOT_URLCONF = "tests.urls"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [Path(__file__).resolve().parent.parent / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "htmx_calendar.context_processors.calendrier",
            ],
        },
    }
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.sites.middleware.CurrentSiteMiddleware",
]

USE_TZ = True
TIME_ZONE = "UTC"
LOGIN_URL = "/accounts/login/"
CRISPY_TEMPLATE_PACK = "bootstrap5"
CRISPY_ALLOWED_TEMPLATE_PACKS = ("uni_form", "bootstrap3", "bootstrap4", "bootstrap5")
STATIC_URL = "/static/"
CALENDRIER_BASE_TEMPLATE = "tests/base.html"

# TEMPORARY, for the conversion check only (plan Task 3). Loads django-cotton
# the way a 0.3.1 host does. Removed again in the same task.
INSTALLED_APPS = [*INSTALLED_APPS, "django_cotton.apps.SimpleAppConfig"]
TEMPLATES[0]["APP_DIRS"] = False
TEMPLATES[0]["OPTIONS"]["loaders"] = [
    (
        "django.template.loaders.cached.Loader",
        [
            "django_cotton.cotton_loader.Loader",
            "django.template.loaders.filesystem.Loader",
            "django.template.loaders.app_directories.Loader",
        ],
    ),
]
TEMPLATES[0]["OPTIONS"]["builtins"] = ["django_cotton.templatetags.cotton"]
COTTON_DIR = "components"
