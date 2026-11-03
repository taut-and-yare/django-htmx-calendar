from .base import *
from .base import MIDDLEWARE

INSTALLED_APPS = INSTALLED_APPS + [
    "django.contrib.messages",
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
    "tests.wagtailapp",
]

# The Wagtail admin reports what a form or bulk action did through messages.
MIDDLEWARE = MIDDLEWARE + ["django.contrib.messages.middleware.MessageMiddleware"]

ROOT_URLCONF = "tests.urls_wagtail"
