from .base import *

INSTALLED_APPS = INSTALLED_APPS + [
    "treebeard",
    "menus",
    "cms",
]

CMS_CONFIRM_VERSION4 = True
CMS_TEMPLATES = [("base.html", "Default")]
