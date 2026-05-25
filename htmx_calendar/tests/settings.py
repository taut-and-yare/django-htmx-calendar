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
    "treebeard",
    "menus",
    "cms",
    "modelcluster",
    "taggit",
    "wagtail",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.embeds",
    "htmx_calendar",
]

SITE_ID = 1
ROOT_URLCONF = "htmx_calendar.tests.urls"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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
CALENDRIER_BASE_TEMPLATE = "htmx_calendar/tests/test_base.html"
CMS_CONFIRM_VERSION4 = True
CMS_TEMPLATES = [("base.html", "Default")]
