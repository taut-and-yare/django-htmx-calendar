# django-htmx-calendar

> **⚠️ Work in progress — not ready for use**
>
> This package is under active development and has not been published to PyPI.
> APIs, templates, and settings will change without notice.
> We'll announce when a stable release is available.

A reusable Django calendar app with HTMX-powered navigation, recurring events,
per-calendar status workflow, and optional CMS integrations.

## 1. What it is

`django-htmx-calendar` provides:

- Monthly, weekly, daily, and yearly calendar views
- Recurring events via `django-recurrence`
- Per-calendar event status workflow (draft → pending → published)
- HTMX-powered view switching without full page reloads
- A pluggable permission system
- Optional djangoCMS plugin and Wagtail StreamField block

## 2. Requirements

- Python 3.11+
- Django 4.2+
- HTMX 1.x (loaded in your base template)
- `django-recurrence`
- `django-crispy-forms`
- `django-htmx`

## 3. Installation

```bash
pip install django-htmx-calendar
```

Add to `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    ...
    "django.contrib.sites",   # required
    "django_htmx",
    "crispy_forms",
    "recurrence",
    "calendrier",
]
```

Include URLs:

```python
# urls.py
from django.urls import include, path

urlpatterns = [
    path("cal/", include("calendrier.urls")),
]
```

Add the context processor:

```python
TEMPLATES = [{
    "OPTIONS": {
        "context_processors": [
            ...
            "calendrier.context_processors.calendrier",
        ],
    },
}]
```

Run migrations:

```bash
python manage.py migrate
```

## 4. Quick start

```python
from django.contrib.sites.models import Site
from calendrier.models import Calendar

site = Site.objects.get_current()
Calendar.objects.create(site=site, name="My Events")
```

Visit `/cal/my-events/monthly/`.

## 5. Permission configuration

By default, any `is_staff` user may add, edit, or delete events. Views are
publicly readable. Override this via:

```python
# settings.py
CALENDRIER_PERMISSION_CHECK = "myapp.auth.my_calendrier_check"
```

Signature:

```python
def my_calendrier_check(user, calendar, action) -> bool:
    ...
```

Available actions (import from `calendrier.permissions`):
`ACTION_VIEW`, `ACTION_ADD_EVENT`, `ACTION_EDIT_EVENT`, `ACTION_DELETE_EVENT`,
`ACTION_PUBLISH_EVENT`, `ACTION_APPROVE_EVENT`.

**Multi-site example:**

```python
def calendrier_permission_check(user, calendar, action):
    from calendrier.permissions import ACTION_VIEW
    if action == ACTION_VIEW:
        return True
    # Allow members of "{SiteName}Editors" group
    group_name = f"{calendar.site.name}Editors"
    return user.groups.filter(name=group_name).exists()
```

**Single-site example:**

```python
def calendrier_permission_check(user, calendar, action):
    from calendrier.permissions import ACTION_VIEW
    if action == ACTION_VIEW:
        return True
    return user.is_authenticated and user.is_active
```

## 6. Template customisation

Set your project's base template:

```python
CALENDRIER_BASE_TEMPLATE = "myapp/base.html"
```

The default block names used by `calendrier/base.html` are `content`,
`extra_head`, and `dialog_content`. If your base uses different names,
create `templates/calendrier/base.html` in your project:

```django
{# templates/calendrier/base.html #}
{% extends "myapp/base.html" %}
{% block main %}{% block calendrier_content %}{% endblock %}{% endblock %}
{% block head_extra %}{% block calendrier_extra_head %}{% endblock %}{% endblock %}
```

**CSS custom properties** — override on `.calendrier-root` in your own CSS:

```css
.calendrier-root {
  --cal-primary: #your-brand-color;
  --cal-border-radius: 0.25rem;
}
```

## 7. djangoCMS integration

```bash
pip install "django-htmx-calendar[cms]"
```

Add `cms` to `INSTALLED_APPS` and add `CurrentSiteMiddleware` to your
middleware stack (required — `get_form` reads `request.site` to scope the
calendar queryset):

```python
MIDDLEWARE = [
    ...
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.sites.middleware.CurrentSiteMiddleware",  # required
    ...
]
```

The `CalendarPlugin` appears in the plugin picker automatically. It enforces
site isolation at three layers:

- **Admin UI**: `get_form()` filters the calendar queryset to `request.site`
- **Model level**: `CalendarPluginModel.clean()` rejects cross-site assignments
- **Render time**: `calendar_permission_required` hard-checks site ID

## 8. Wagtail integration

```bash
pip install "django-htmx-calendar[wagtail]"
```

`Calendar` is automatically registered as a Wagtail snippet, scoped to the
current site in the Wagtail admin.

Add a calendar to any StreamField:

```python
from calendrier.wagtail_blocks import CalendarChooserBlock

body = StreamField([("calendar", CalendarChooserBlock())])
```

To extend the admin queryset scoping, subclass `CalendarSnippetViewSet`:

```python
from calendrier.wagtail_hooks import CalendarSnippetViewSet

class MyCalendarViewSet(CalendarSnippetViewSet):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(...)  # additional filtering
```

**Known limitation**: block-level validation cannot access the parent page's
site. The render-time `calendar_permission_required` check is the final
safety net for cross-site data.

## 9. Development

```bash
make dev        # first-time setup: create .venv, migrate all sandbox DBs, seed demo data
make serve      # plain sandbox at http://localhost:8000/cal/demo/monthly/
make serve-cms  # djangoCMS sandbox at http://localhost:8000/fr/cal/demo/monthly/
make serve-wagtail  # Wagtail sandbox at http://localhost:8000/cal/demo/monthly/
make test       # run all test suites
```

Run `make help` for the full list of available targets.

## 10. Settings reference

| Setting | Type | Default | Description |
|---|---|---|---|
| `CALENDRIER_PERMISSION_CHECK` | `str` (dotted path) | `None` (uses default) | Dotted path to permission check callable `(user, calendar, action) -> bool` |
| `CALENDRIER_BASE_TEMPLATE` | `str` | `"base.html"` | Template name that `calendrier/base.html` extends |
