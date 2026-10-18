from .base import *

INSTALLED_APPS = INSTALLED_APPS + [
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

ROOT_URLCONF = "tests.urls_wagtail"
