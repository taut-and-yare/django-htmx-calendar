# Sandbox Apps Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create three minimal runnable Django projects under `sandbox/` (plain, djangocms, wagtail) for manual testing and development of django-htmx-calendar, each extending the existing `tests/settings/` tiers.

**Architecture:** Each sandbox variant lives in `sandbox/<variant>/` with its own `settings.py`, `urls.py`, and `templates/base.html`. A single `manage.py` at the project root defaults to the plain sandbox; other variants are selected with `--settings=sandbox.<variant>.settings`. A shared `sandbox` Django app provides the `create_sample_data` management command that all three variants can call. Sandbox settings import from the corresponding `tests/settings/<tier>.py` and override only what differs: database path (file-based SQLite instead of `:memory:`), `ROOT_URLCONF`, `DEBUG`, and a handful of missing middlewares/apps that the test tier omits but a real runserver needs.

**Tech Stack:** Django 5.2, django-cms 5.x, Wagtail 7.x, Python 3.11+, Bootstrap 5 (CDN), HTMX 2.x (CDN).

---

## File Map

| Path | Action | Responsibility |
|---|---|---|
| `manage.py` | Create | Django entry point; defaults to `sandbox.plain.settings` |
| `sandbox/__init__.py` | Create | Makes `sandbox` a Python package |
| `sandbox/apps.py` | Create | `SandboxConfig` Django app config |
| `sandbox/management/__init__.py` | Create | Management commands package |
| `sandbox/management/commands/__init__.py` | Create | Commands package |
| `sandbox/management/commands/create_sample_data.py` | Create | Seeds Site, Calendar, Events for all variants |
| `sandbox/plain/__init__.py` | Create | Plain sub-package |
| `sandbox/plain/settings.py` | Create | Extends `tests.settings.base`; file DB, runserver extras |
| `sandbox/plain/urls.py` | Create | admin + auth + `htmx_calendar.urls` |
| `sandbox/plain/templates/base.html` | Create | Bootstrap 5 + HTMX shell |
| `sandbox/plain/templates/registration/login.html` | Create | Minimal login form |
| `sandbox/djangocms/__init__.py` | Create | CMS sub-package |
| `sandbox/djangocms/settings.py` | Create | Extends `tests.settings.cms`; adds messages, CMS middleware, i18n |
| `sandbox/djangocms/urls.py` | Create | admin + CMS urls + `htmx_calendar.urls` |
| `sandbox/djangocms/templates/base.html` | Create | Sekizai-aware Bootstrap 5 + HTMX shell |
| `sandbox/djangocms/templates/registration/login.html` | Create | Minimal login form |
| `sandbox/wagtail/__init__.py` | Create | Wagtail sub-package |
| `sandbox/wagtail/settings.py` | Create | Extends `tests.settings.wagtail`; adds messages, Wagtail extras |
| `sandbox/wagtail/urls.py` | Create | admin + wagtail admin + `htmx_calendar.urls` + wagtail catch-all |
| `sandbox/wagtail/templates/base.html` | Create | Bootstrap 5 + HTMX shell |
| `sandbox/wagtail/templates/registration/login.html` | Create | Minimal login form |

---

## Task 1: Scaffold — manage.py and sandbox package

**Files:**
- Create: `manage.py`
- Create: `sandbox/__init__.py`
- Create: `sandbox/apps.py`
- Create: `sandbox/management/__init__.py`
- Create: `sandbox/management/commands/__init__.py`
- Create: `sandbox/plain/__init__.py`
- Create: `sandbox/djangocms/__init__.py`
- Create: `sandbox/wagtail/__init__.py`

- [ ] **Step 1: Verify current project root**

Run: `ls /Users/fekioh/work/django-htmx-calendar/`

Expected: shows `htmx_calendar/`, `tests/`, `pyproject.toml` — no `manage.py` yet.

- [ ] **Step 2: Create manage.py at project root**

```python
#!/usr/bin/env python
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sandbox.plain.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Create sandbox package files**

`sandbox/__init__.py` — empty file.

`sandbox/apps.py`:
```python
from django.apps import AppConfig


class SandboxConfig(AppConfig):
    name = "sandbox"
    label = "sandbox"
    verbose_name = "Sandbox"
```

`sandbox/management/__init__.py` — empty file.

`sandbox/management/commands/__init__.py` — empty file.

`sandbox/plain/__init__.py` — empty file.

`sandbox/djangocms/__init__.py` — empty file.

`sandbox/wagtail/__init__.py` — empty file.

- [ ] **Step 4: Verify package structure**

Run: `find sandbox/ -name "*.py" | sort`

Expected:
```
sandbox/__init__.py
sandbox/apps.py
sandbox/djangocms/__init__.py
sandbox/management/__init__.py
sandbox/management/commands/__init__.py
sandbox/plain/__init__.py
sandbox/wagtail/__init__.py
```

- [ ] **Step 5: Commit**

```bash
git add manage.py sandbox/
git commit -m "chore: scaffold sandbox package + manage.py entry point"
```

---

## Task 2: Plain sandbox — settings, URLs, templates

**Files:**
- Create: `sandbox/plain/settings.py`
- Create: `sandbox/plain/urls.py`
- Create: `sandbox/plain/templates/base.html`
- Create: `sandbox/plain/templates/registration/login.html`

The plain sandbox extends `tests.settings.base` and overrides only what a real runserver needs: a file-based database, `DEBUG=True`, `ROOT_URLCONF`, and the extra middleware/apps that the in-memory test tier omits (messages, common, CSRF, clickjacking).

`tests.settings.base` uses `ROOT_URLCONF = "tests.urls"` and `DATABASES["NAME"] = ":memory:"` — both must be replaced. It also lacks `django.contrib.messages` and the four standard middlewares the admin and login views require.

- [ ] **Step 1: Attempt check before settings exist**

Run: `python manage.py check --settings=sandbox.plain.settings`

Expected: `ModuleNotFoundError: No module named 'sandbox.plain.settings'`

- [ ] **Step 2: Create sandbox/plain/settings.py**

```python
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
```

- [ ] **Step 3: Create sandbox/plain/urls.py**

```python
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path(
        "accounts/logout/",
        auth_views.LogoutView.as_view(next_page="/accounts/login/"),
        name="logout",
    ),
    path("cal/", include("htmx_calendar.urls")),
]
```

- [ ] **Step 4: Create sandbox/plain/templates/base.html**

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block title %}Calendar — Plain Sandbox{% endblock %}</title>
    <link
        href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
        rel="stylesheet"
        integrity="sha384-QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH"
        crossorigin="anonymous"
    >
    <script
        src="https://unpkg.com/htmx.org@2.0.4"
        integrity="sha384-HGfztofotfshcF7+8n44JQL2oJmowVChPTg48S+jvZoztPfvwD79OC/LTtG6dMp+"
        crossorigin="anonymous"
        defer
    ></script>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark mb-4">
        <div class="container-fluid">
            <span class="navbar-brand">django-htmx-calendar · plain</span>
            <div class="ms-auto">
                {% if user.is_authenticated %}
                    <span class="text-light me-3">{{ user.username }}</span>
                    <a class="btn btn-sm btn-outline-light" href="{% url 'logout' %}">Logout</a>
                {% else %}
                    <a class="btn btn-sm btn-outline-light" href="{% url 'login' %}">Login</a>
                {% endif %}
            </div>
        </div>
    </nav>
    <div class="container-fluid">
        {% if messages %}
            {% for message in messages %}
                <div class="alert alert-{{ message.tags }} alert-dismissible fade show">
                    {{ message }}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>
            {% endfor %}
        {% endif %}
        {% block content %}{% endblock %}
    </div>
    <script
        src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"
        integrity="sha384-YvpcrYf0tY3lHB60NNkmXc4s9bIOgUxi8T/jzmqAyeXAQDl0ckb5t4fYoF5L46tJ"
        crossorigin="anonymous"
    ></script>
</body>
</html>
```

- [ ] **Step 5: Create sandbox/plain/templates/registration/login.html**

```html
{% extends "base.html" %}

{% block title %}Login — Plain Sandbox{% endblock %}

{% block content %}
<div class="row justify-content-center mt-5">
    <div class="col-md-4">
        <div class="card">
            <div class="card-header"><h5 class="mb-0">Login</h5></div>
            <div class="card-body">
                <form method="post">
                    {% csrf_token %}
                    {{ form.as_p }}
                    <button type="submit" class="btn btn-primary w-100">Sign in</button>
                </form>
            </div>
        </div>
    </div>
</div>
{% endblock %}
```

- [ ] **Step 6: Run system check**

Run: `python manage.py check --settings=sandbox.plain.settings`

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 7: Run migrations**

Run: `python manage.py migrate --settings=sandbox.plain.settings`

Expected: Applies all migrations; last line confirms `Running migrations: ...` or `No migrations to apply.`

- [ ] **Step 8: Commit**

```bash
git add sandbox/plain/
git commit -m "feat: add plain sandbox (settings, urls, templates)"
```

---

## Task 3: CMS sandbox — settings, URLs, templates

**Files:**
- Create: `sandbox/djangocms/settings.py`
- Create: `sandbox/djangocms/urls.py`
- Create: `sandbox/djangocms/templates/base.html`
- Create: `sandbox/djangocms/templates/registration/login.html`

The CMS sandbox extends `tests.settings.cms` (which itself extends base). Beyond the plain extras, it needs: `django.contrib.messages`, `sekizai` (required by django-cms for block rendering), the five CMS middleware classes, i18n settings, and sekizai + CMS context processors. Language must be `"fr"` (CMS page namespace registration depends on it — see project memory).

- [ ] **Step 1: Attempt check before settings exist**

Run: `python manage.py check --settings=sandbox.djangocms.settings`

Expected: `ModuleNotFoundError: No module named 'sandbox.djangocms.settings'`

- [ ] **Step 2: Create sandbox/djangocms/settings.py**

```python
from pathlib import Path

from tests.settings.cms import *

BASE_DIR = Path(__file__).resolve().parent.parent.parent

DEBUG = True
SECRET_KEY = "django-insecure-sandbox-cms-not-for-production"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "sandbox" / "cms" / "db.sqlite3",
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
        "DIRS": [BASE_DIR / "sandbox" / "cms" / "templates"],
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

MEDIA_ROOT = BASE_DIR / "sandbox" / "cms" / "media"
MEDIA_URL = "/media/"
CALENDRIER_BASE_TEMPLATE = "base.html"
```

- [ ] **Step 3: Create sandbox/djangocms/urls.py**

```python
from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path(
        "accounts/logout/",
        auth_views.LogoutView.as_view(next_page="/accounts/login/"),
        name="logout",
    ),
]

urlpatterns += i18n_patterns(
    path("cal/", include("htmx_calendar.urls")),
    path("", include("cms.urls")),
)
```

- [ ] **Step 4: Create sandbox/djangocms/templates/base.html**

The CMS sandbox base template must include `{% load sekizai_tags %}` and the two `{% render_block %}` calls so that CMS toolbar JS and plugin CSS are injected properly.

```html
{% load sekizai_tags %}
<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block title %}Calendar — CMS Sandbox{% endblock %}</title>
    <link
        href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
        rel="stylesheet"
        integrity="sha384-QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH"
        crossorigin="anonymous"
    >
    <script
        src="https://unpkg.com/htmx.org@2.0.4"
        integrity="sha384-HGfztofotfshcF7+8n44JQL2oJmowVChPTg48S+jvZoztPfvwD79OC/LTtG6dMp+"
        crossorigin="anonymous"
        defer
    ></script>
    {% render_block "css" %}
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark mb-4">
        <div class="container-fluid">
            <span class="navbar-brand">django-htmx-calendar · cms</span>
            <div class="ms-auto">
                {% if user.is_authenticated %}
                    <span class="text-light me-3">{{ user.username }}</span>
                    <a class="btn btn-sm btn-outline-light" href="{% url 'logout' %}">Logout</a>
                {% else %}
                    <a class="btn btn-sm btn-outline-light" href="{% url 'login' %}">Login</a>
                {% endif %}
            </div>
        </div>
    </nav>
    <div class="container-fluid">
        {% if messages %}
            {% for message in messages %}
                <div class="alert alert-{{ message.tags }} alert-dismissible fade show">
                    {{ message }}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>
            {% endfor %}
        {% endif %}
        {% block content %}{% endblock %}
    </div>
    <script
        src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"
        integrity="sha384-YvpcrYf0tY3lHB60NNkmXc4s9bIOgUxi8T/jzmqAyeXAQDl0ckb5t4fYoF5L46tJ"
        crossorigin="anonymous"
    ></script>
    {% render_block "js" %}
</body>
</html>
```

- [ ] **Step 5: Create sandbox/djangocms/templates/registration/login.html**

```html
{% extends "base.html" %}

{% block title %}Login — CMS Sandbox{% endblock %}

{% block content %}
<div class="row justify-content-center mt-5">
    <div class="col-md-4">
        <div class="card">
            <div class="card-header"><h5 class="mb-0">Login</h5></div>
            <div class="card-body">
                <form method="post">
                    {% csrf_token %}
                    {{ form.as_p }}
                    <button type="submit" class="btn btn-primary w-100">Sign in</button>
                </form>
            </div>
        </div>
    </div>
</div>
{% endblock %}
```

- [ ] **Step 6: Run system check**

Run: `python manage.py check --settings=sandbox.djangocms.settings`

Expected: `System check identified no issues (0 silenced).`

If you see `ModuleNotFoundError: No module named 'sekizai'`, install it: `pip install django-sekizai` (it's a dependency of django-cms — if django-cms is installed it should already be present).

- [ ] **Step 7: Run migrations**

Run: `python manage.py migrate --settings=sandbox.djangocms.settings`

Expected: Applies all migrations including CMS tables.

- [ ] **Step 8: Commit**

```bash
git add sandbox/djangocms/
git commit -m "feat: add cms sandbox (settings, urls, templates)"
```

---

## Task 4: Wagtail sandbox — settings, URLs, templates

**Files:**
- Create: `sandbox/wagtail/settings.py`
- Create: `sandbox/wagtail/urls.py`
- Create: `sandbox/wagtail/templates/base.html`
- Create: `sandbox/wagtail/templates/registration/login.html`

The Wagtail sandbox extends `tests.settings.wagtail`. Beyond the plain extras, it needs `wagtail.contrib.redirects` and `wagtail.contrib.forms` (commonly needed), plus `WAGTAIL_SITE_NAME` and `WAGTAILADMIN_BASE_URL`.

- [ ] **Step 1: Attempt check before settings exist**

Run: `python manage.py check --settings=sandbox.wagtail.settings`

Expected: `ModuleNotFoundError: No module named 'sandbox.wagtail.settings'`

- [ ] **Step 2: Create sandbox/wagtail/settings.py**

```python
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
```

- [ ] **Step 3: Create sandbox/wagtail/urls.py**

```python
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from wagtail import urls as wagtail_urls
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls

urlpatterns = [
    path("admin/", admin.site.urls),
    path("wagtail/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path(
        "accounts/logout/",
        auth_views.LogoutView.as_view(next_page="/accounts/login/"),
        name="logout",
    ),
    path("cal/", include("htmx_calendar.urls")),
    path("", include(wagtail_urls)),
]
```

- [ ] **Step 4: Create sandbox/wagtail/templates/base.html**

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block title %}Calendar — Wagtail Sandbox{% endblock %}</title>
    <link
        href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
        rel="stylesheet"
        integrity="sha384-QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH"
        crossorigin="anonymous"
    >
    <script
        src="https://unpkg.com/htmx.org@2.0.4"
        integrity="sha384-HGfztofotfshcF7+8n44JQL2oJmowVChPTg48S+jvZoztPfvwD79OC/LTtG6dMp+"
        crossorigin="anonymous"
        defer
    ></script>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark mb-4">
        <div class="container-fluid">
            <span class="navbar-brand">django-htmx-calendar · wagtail</span>
            <div class="ms-auto">
                {% if user.is_authenticated %}
                    <span class="text-light me-3">{{ user.username }}</span>
                    <a class="btn btn-sm btn-outline-light" href="{% url 'logout' %}">Logout</a>
                {% else %}
                    <a class="btn btn-sm btn-outline-light" href="{% url 'login' %}">Login</a>
                {% endif %}
            </div>
        </div>
    </nav>
    <div class="container-fluid">
        {% if messages %}
            {% for message in messages %}
                <div class="alert alert-{{ message.tags }} alert-dismissible fade show">
                    {{ message }}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>
            {% endfor %}
        {% endif %}
        {% block content %}{% endblock %}
    </div>
    <script
        src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"
        integrity="sha384-YvpcrYf0tY3lHB60NNkmXc4s9bIOgUxi8T/jzmqAyeXAQDl0ckb5t4fYoF5L46tJ"
        crossorigin="anonymous"
    ></script>
</body>
</html>
```

- [ ] **Step 5: Create sandbox/wagtail/templates/registration/login.html**

```html
{% extends "base.html" %}

{% block title %}Login — Wagtail Sandbox{% endblock %}

{% block content %}
<div class="row justify-content-center mt-5">
    <div class="col-md-4">
        <div class="card">
            <div class="card-header"><h5 class="mb-0">Login</h5></div>
            <div class="card-body">
                <form method="post">
                    {% csrf_token %}
                    {{ form.as_p }}
                    <button type="submit" class="btn btn-primary w-100">Sign in</button>
                </form>
            </div>
        </div>
    </div>
</div>
{% endblock %}
```

- [ ] **Step 6: Run system check**

Run: `python manage.py check --settings=sandbox.wagtail.settings`

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 7: Run migrations**

Run: `python manage.py migrate --settings=sandbox.wagtail.settings`

Expected: Applies all migrations including Wagtail tables.

- [ ] **Step 8: Commit**

```bash
git add sandbox/wagtail/
git commit -m "feat: add wagtail sandbox (settings, urls, templates)"
```

---

## Task 5: create_sample_data management command

**Files:**
- Create: `sandbox/management/commands/create_sample_data.py`

The command is idempotent (`get_or_create` throughout) so it can be run safely multiple times. It creates: one `Site` (id=1, `localhost:8000`), one `Calendar` (slug `demo`), three `Event` instances with varied recurrences (weekly, monthly, one-off), and `EventInCalendar` memberships with `status=PUBLISHED`.

- [ ] **Step 1: Attempt the command before it exists**

Run: `python manage.py create_sample_data --settings=sandbox.plain.settings`

Expected: `Unknown command: 'create_sample_data'`

- [ ] **Step 2: Create the command**

`sandbox/management/commands/create_sample_data.py`:

```python
from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand
from django.utils import timezone
from recurrence import Recurrence, Rule

from htmx_calendar.models import Calendar, Event, EventInCalendar


class Command(BaseCommand):
    help = "Seeds sample Site, Calendar, and Events for sandbox manual testing."

    def handle(self, *args, **options):
        site, _ = Site.objects.update_or_create(
            id=1,
            defaults={"domain": "localhost:8000", "name": "Sandbox"},
        )
        self.stdout.write(f"  Site: {site}")

        calendar, created = Calendar.objects.get_or_create(
            site=site,
            slug="demo",
            defaults={"name": "Demo Calendar"},
        )
        action = "Created" if created else "Already exists"
        self.stdout.write(f"  {action} calendar: {calendar}")

        now = timezone.now().replace(minute=0, second=0, microsecond=0)

        events_data = [
            {
                "title": "Weekly standup",
                "duration": 30,
                "dtstart": now.replace(hour=9),
                "recurrences": Recurrence(rrules=[Rule("WEEKLY")]),
            },
            {
                "title": "Monthly review",
                "duration": 60,
                "dtstart": now.replace(day=1, hour=14),
                "recurrences": Recurrence(rrules=[Rule("MONTHLY")]),
            },
            {
                "title": "One-off workshop",
                "duration": 120,
                "dtstart": now.replace(hour=10),
                "recurrences": Recurrence(rdates=[now.replace(hour=10)]),
            },
        ]

        for data in events_data:
            event, created = Event.objects.get_or_create(
                site=site,
                title=data["title"],
                defaults={
                    "duration": data["duration"],
                    "dtstart": data["dtstart"],
                    "recurrences": data["recurrences"],
                },
            )
            action = "Created" if created else "Already exists"
            self.stdout.write(f"  {action} event: {event}")
            EventInCalendar.objects.get_or_create(
                event=event,
                calendar=calendar,
                defaults={"status": EventInCalendar.Status.PUBLISHED},
            )

        self.stdout.write(
            self.style.SUCCESS(
                "\nSample data ready.\n"
                "  Calendar URL: http://localhost:8000/cal/demo/monthly/\n"
                "  Django admin: http://localhost:8000/admin/\n"
            )
        )
```

- [ ] **Step 3: Verify the command is discovered**

Run: `python manage.py help --settings=sandbox.plain.settings | grep create_sample`

Expected: `create_sample_data`

- [ ] **Step 4: Run against plain sandbox**

Run: `python manage.py create_sample_data --settings=sandbox.plain.settings`

Expected output:
```
  Site: Sandbox (localhost:8000)
  Created calendar: Demo Calendar (localhost:8000)
  Created event: Weekly standup
  Created event: Monthly review
  Created event: One-off workshop

Sample data ready.
  Calendar URL: http://localhost:8000/cal/demo/monthly/
  Django admin: http://localhost:8000/admin/
```

- [ ] **Step 5: Verify idempotency — run a second time**

Run: `python manage.py create_sample_data --settings=sandbox.plain.settings`

Expected output: identical but all lines say `Already exists` instead of `Created`.

- [ ] **Step 6: Commit**

```bash
git add sandbox/management/
git commit -m "feat: add create_sample_data management command"
```

---

## Task 6: CMS and Wagtail sample data + superuser helper + README

**Files:**
- Create: `sandbox/README.md`

All three sandboxes share the same `create_sample_data` command. This task seeds the CMS and Wagtail databases and adds a `README.md` documenting how to run each sandbox.

- [ ] **Step 1: Seed CMS sandbox database**

Run: `python manage.py migrate --settings=sandbox.djangocms.settings`

(Already done in Task 3, but confirm no errors.)

Run: `python manage.py create_sample_data --settings=sandbox.djangocms.settings`

Expected: Same output as Task 5 Step 4.

- [ ] **Step 2: Create CMS superuser**

Run: `python manage.py createsuperuser --settings=sandbox.djangocms.settings`

Enter username `admin`, email `admin@localhost`, password `admin` (dev only — this is a local sandbox).

- [ ] **Step 3: Seed Wagtail sandbox database**

Run: `python manage.py create_sample_data --settings=sandbox.wagtail.settings`

Expected: Same output as Task 5 Step 4.

- [ ] **Step 4: Create Wagtail superuser**

Run: `python manage.py createsuperuser --settings=sandbox.wagtail.settings`

Enter username `admin`, email `admin@localhost`, password `admin`.

- [ ] **Step 5: Create sandbox/README.md**

```markdown
# Sandbox Apps

Three minimal Django projects for manual testing and development of django-htmx-calendar.
None of these are shipped in the package — they exist only for local development.

## Quick start (first time)

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Seed a sandbox (run once; idempotent)
python manage.py migrate --settings=sandbox.plain.settings
python manage.py create_sample_data --settings=sandbox.plain.settings
python manage.py createsuperuser --settings=sandbox.plain.settings
```

## Running each sandbox

| Sandbox | Command | Key URLs |
|---|---|---|
| plain | `python manage.py runserver --settings=sandbox.plain.settings` | `/cal/demo/monthly/` · `/admin/` |
| cms | `python manage.py runserver --settings=sandbox.djangocms.settings` | `/fr/cal/demo/monthly/` · `/admin/` · CMS toolbar |
| wagtail | `python manage.py runserver --settings=sandbox.wagtail.settings` | `/cal/demo/monthly/` · `/wagtail/` · `/admin/` |

## Settings inheritance

```
tests/settings/base.py       ← sandbox/plain/settings.py
tests/settings/cms.py        ← sandbox/djangocms/settings.py
tests/settings/wagtail.py    ← sandbox/wagtail/settings.py
```

Sandbox settings override: `DATABASES` (file-based SQLite), `ROOT_URLCONF`, `DEBUG=True`,
and add `django.contrib.messages` + its middleware/context processor.

## Database files

Each sandbox writes to its own SQLite file (git-ignored):

- `sandbox/plain/db.sqlite3`
- `sandbox/djangocms/db.sqlite3`
- `sandbox/wagtail/db.sqlite3`
```

- [ ] **Step 6: Add sandbox db files to .gitignore**

Read `.gitignore` first, then append:
```
# Sandbox databases
sandbox/plain/db.sqlite3
sandbox/djangocms/db.sqlite3
sandbox/wagtail/db.sqlite3
sandbox/plain/media/
sandbox/djangocms/media/
sandbox/wagtail/media/
```

- [ ] **Step 7: Final smoke check — all three variants**

Run: `python manage.py check --settings=sandbox.plain.settings`
Expected: `System check identified no issues (0 silenced).`

Run: `python manage.py check --settings=sandbox.djangocms.settings`
Expected: `System check identified no issues (0 silenced).`

Run: `python manage.py check --settings=sandbox.wagtail.settings`
Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 8: Commit**

```bash
git add sandbox/README.md .gitignore
git commit -m "docs: add sandbox README and gitignore db files"
```

---

## Developer Quick Reference

After completing all tasks, a developer onboarding to this repo can get a running calendar in under two minutes:

```bash
# Clone and install
git clone <repo>
pip install -e ".[dev]"

# Plain sandbox (no optional integrations needed)
python manage.py migrate
python manage.py create_sample_data
python manage.py createsuperuser
python manage.py runserver
# → open http://localhost:8000/cal/demo/monthly/

# CMS sandbox
python manage.py migrate --settings=sandbox.djangocms.settings
python manage.py create_sample_data --settings=sandbox.djangocms.settings
python manage.py createsuperuser --settings=sandbox.djangocms.settings
python manage.py runserver --settings=sandbox.djangocms.settings
# → open http://localhost:8000/fr/cal/demo/monthly/

# Wagtail sandbox
python manage.py migrate --settings=sandbox.wagtail.settings
python manage.py create_sample_data --settings=sandbox.wagtail.settings
python manage.py createsuperuser --settings=sandbox.wagtail.settings
python manage.py runserver --settings=sandbox.wagtail.settings
# → open http://localhost:8000/cal/demo/monthly/
#   Wagtail admin at http://localhost:8000/wagtail/
```
