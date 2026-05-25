# Rename App Label: calendrier → htmx_calendar

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rename the Django app label from `calendrier` to `htmx_calendar` across the package and both host projects (saint_laurent_s3, multi_site).

**Architecture:** `git mv` renames the package directory; all intra-package imports use relative paths so only the `apps.py` `name` field, migration dependency tuples, template paths, static paths, URL namespace, and host-project integration points need updating. A new migration 0010 renames DB tables and updates `django_content_type`; a one-time SQL statement handles `django_migrations` in existing databases.

**Tech Stack:** Django 4.2+, pytest-django, DjangoCMS 4 (saint_laurent_s3), Wagtail (multi_site)

---

## File Map

**django-htmx-calendar package:**
- Rename: `calendrier/` → `htmx_calendar/` (directory, all contents)
- Modify: `htmx_calendar/apps.py` — change `name`, rename class
- Modify: `htmx_calendar/urls.py` — change `app_name`
- Modify: `htmx_calendar/views.py` — 3 template path strings
- Modify: `htmx_calendar/cms_plugins.py` — 1 template path string
- Modify: `htmx_calendar/tests/settings.py` — INSTALLED_APPS, ROOT_URLCONF, context processor
- Modify: `htmx_calendar/tests/urls.py` — include path
- Modify: `htmx_calendar/tests/conftest.py` — 2 imports
- Modify: `htmx_calendar/tests/test_apps.py` — class name + __import__ + setting path
- Modify: `htmx_calendar/migrations/0001–0009` — dependency tuples + model references
- Create: `htmx_calendar/migrations/0010_rename_app.py` — DB table renames + content_type update
- Rename: `htmx_calendar/static/calendrier/` → `htmx_calendar/static/htmx_calendar/`
- Rename: static files `calendrier.css` → `htmx_calendar.css`, `calendrier.js` → `htmx_calendar.js`
- Rename: `htmx_calendar/templates/calendrier/` → `htmx_calendar/templates/htmx_calendar/`
- Modify: all `templates/htmx_calendar/*.html` — extends/include paths, static refs, url tags
- Modify: all `templates/components/*.html` — url namespace tags
- Modify: `pyproject.toml` — packages list
- Modify: `pytest.ini` — DJANGO_SETTINGS_MODULE

**saint_laurent_s3:**
- Modify: `config/settings/base.py` — INSTALLED_APPS, context processor
- Modify: `config/urls.py` — include module path + namespace
- Rename dir: `saint_laurent_le_minier/templates/calendrier/` → `.../templates/htmx_calendar/`
- Modify: `saint_laurent_le_minier/templates/htmx_calendar/base.html` — static refs
- Modify: `saint_laurent_le_minier/apps/events/management/commands/import_legacy_events.py` — imports
- Modify: `saint_laurent_le_minier/apps/events/tests.py` — imports
- Modify: `tests/e2e/conftest.py` — import
- Modify: `tests/e2e/test_calendar_js.py` — static URL strings + locator strings

**multi_site:**
- Modify: `config/settings/base.py` — INSTALLED_APPS, context processor
- Modify: `config/urls.py` — include module path + namespace
- Modify: `tests/e2e/conftest.py` — import
- Modify: `tests/e2e/test_calendar_edit.py` — imports (URL paths stay as `/calendrier/`)
- Modify: `multi_site/conftest.py` — import
- Modify: `multi_site/sites/renaud/models.py` — imports
- Modify: `multi_site/sites/renaud/templates/components/monthly_grid.html` — url tags
- Modify: `multi_site/templates/renaud/stages/stages_index.html` — include path + url tag
- Modify: `multi_site/templates/renaud/stages_calendar.html` (if it exists) — same

---

## Task 0: Commit Pre-existing Uncommitted Changes

**Files:**
- Commit: `calendrier/cms_plugins.py`, `calendrier/forms.py`, `calendrier/templates/calendrier/modal_form.html`, `calendrier/templates/components/header_section.html`, `calendrier/templates/components/mode_toggle.html`, `calendrier/templates/calendrier/cms_monthly_calendar.html`

- [ ] **Step 1: Stage and commit pre-existing changes**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add calendrier/cms_plugins.py calendrier/forms.py \
  calendrier/templates/calendrier/modal_form.html \
  calendrier/templates/components/header_section.html \
  calendrier/templates/components/mode_toggle.html \
  calendrier/templates/calendrier/cms_monthly_calendar.html
git commit -m "fix: pre-existing changes before app rename (cms_plugins, forms, templates)"
```

---

## Task 1: Rename Package Directory and Update Root Config Files

**Files:**
- Rename dir: `calendrier/` → `htmx_calendar/`
- Modify: `pyproject.toml` line 35
- Modify: `pytest.ini` line 2
- Modify: `htmx_calendar/apps.py`

- [ ] **Step 1: Rename the package directory with git**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git mv calendrier htmx_calendar
```

- [ ] **Step 2: Update `apps.py`**

Edit `htmx_calendar/apps.py`. Replace the full content with:

```python
from importlib import import_module

from django.apps import AppConfig
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class HtmxCalendarConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "htmx_calendar"
    verbose_name = "HTMX Calendar"

    def ready(self):
        setting = getattr(settings, "CALENDRIER_PERMISSION_CHECK", None)
        if not setting:
            return
        module_path, attr = setting.rsplit(".", 1)
        try:
            module = import_module(module_path)
            fn = getattr(module, attr)
        except (ImportError, AttributeError) as exc:
            msg = (
                f"CALENDRIER_PERMISSION_CHECK '{setting}' could not be imported: {exc}"
            )
            raise ImproperlyConfigured(msg) from exc
        if not callable(fn):
            msg = f"CALENDRIER_PERMISSION_CHECK '{setting}' is not callable."
            raise ImproperlyConfigured(msg)
```

- [ ] **Step 3: Update `pyproject.toml`**

In `pyproject.toml` change line 35 from:
```toml
packages = ["calendrier"]
```
to:
```toml
packages = ["htmx_calendar"]
```

- [ ] **Step 4: Update `pytest.ini`**

In `pytest.ini` change line 2 from:
```ini
DJANGO_SETTINGS_MODULE = calendrier.tests.settings
```
to:
```ini
DJANGO_SETTINGS_MODULE = htmx_calendar.tests.settings
```

- [ ] **Step 5: Commit**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add htmx_calendar/apps.py pyproject.toml pytest.ini
git commit -m "refactor: rename package directory calendrier → htmx_calendar, update apps.py"
```

---

## Task 2: Update URLs and Views

**Files:**
- Modify: `htmx_calendar/urls.py`
- Modify: `htmx_calendar/views.py`
- Modify: `htmx_calendar/cms_plugins.py`

- [ ] **Step 1: Update `urls.py` app_name**

In `htmx_calendar/urls.py`, change:
```python
app_name = "calendrier"
```
to:
```python
app_name = "htmx_calendar"
```

- [ ] **Step 2: Update template paths in `views.py`**

In `htmx_calendar/views.py`, make three replacements:

Line ~39:
```python
    return f"calendrier/{mode}_calendar.html"
```
→
```python
    return f"htmx_calendar/{mode}_calendar.html"
```

Line ~197 (first occurrence):
```python
        "calendrier/modal_form.html",
```
→
```python
        "htmx_calendar/modal_form.html",
```

Line ~242 (second occurrence):
```python
        "calendrier/modal_form.html",
```
→
```python
        "htmx_calendar/modal_form.html",
```

- [ ] **Step 3: Update template path in `cms_plugins.py`**

In `htmx_calendar/cms_plugins.py`, change:
```python
        render_template = "calendrier/cms_monthly_calendar.html"
```
to:
```python
        render_template = "htmx_calendar/cms_monthly_calendar.html"
```

- [ ] **Step 4: Commit**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add htmx_calendar/urls.py htmx_calendar/views.py htmx_calendar/cms_plugins.py
git commit -m "refactor: update URL namespace and template paths to htmx_calendar"
```

---

## Task 3: Rename Template and Static Directories

**Files:**
- Rename dir: `htmx_calendar/templates/calendrier/` → `htmx_calendar/templates/htmx_calendar/`
- Rename: `htmx_calendar/static/calendrier/calendrier.css` → `htmx_calendar/static/htmx_calendar/htmx_calendar.css`
- Rename: `htmx_calendar/static/calendrier/calendrier.js` → `htmx_calendar/static/htmx_calendar/htmx_calendar.js`

- [ ] **Step 1: Rename the templates subdirectory**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git mv htmx_calendar/templates/calendrier htmx_calendar/templates/htmx_calendar
```

- [ ] **Step 2: Rename the static subdirectory and files**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git mv htmx_calendar/static/calendrier htmx_calendar/static/htmx_calendar
git mv htmx_calendar/static/htmx_calendar/calendrier.css htmx_calendar/static/htmx_calendar/htmx_calendar.css
git mv htmx_calendar/static/htmx_calendar/calendrier.js htmx_calendar/static/htmx_calendar/htmx_calendar.js
```

- [ ] **Step 3: Commit**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add -A
git commit -m "refactor: rename template and static directories from calendrier to htmx_calendar"
```

---

## Task 4: Update Template File Contents

This updates all `{% extends %}`, `{% include %}`, `{% url %}`, and `{% static %}` references inside the now-renamed template files.

**Files:**
- Modify: `htmx_calendar/templates/htmx_calendar/base.html`
- Modify: `htmx_calendar/templates/htmx_calendar/daily_calendar.html`
- Modify: `htmx_calendar/templates/htmx_calendar/weekly_calendar.html`
- Modify: `htmx_calendar/templates/htmx_calendar/monthly_calendar.html`
- Modify: `htmx_calendar/templates/htmx_calendar/yearly_calendar.html`
- Modify: `htmx_calendar/templates/htmx_calendar/modal_form.html`
- Modify: `htmx_calendar/templates/htmx_calendar/cms_monthly_calendar.html`
- Modify: `htmx_calendar/templates/htmx_calendar/tests/test_base.html` (if it has refs)
- Modify: `htmx_calendar/templates/components/base.html` (if exists)
- Modify: `htmx_calendar/templates/components/*.html` — all `{% url 'calendrier:` → `{% url 'htmx_calendar:`

- [ ] **Step 1: Update `htmx_calendar/templates/htmx_calendar/base.html`**

Replace content:
```django
{% extends calendrier_base_template %}
{% load static %}
{% block head %}
  <link rel="stylesheet" href="{% static 'htmx_calendar/htmx_calendar.css' %}">
  <script src="{% static 'htmx_calendar/htmx_calendar.js' %}" defer></script>
  {% block calendrier_extra_head %}{% endblock %}
{% endblock %}
{% block body %}
    <div id="dialog">{% block calendrier_dialog_content %}{% endblock %}</div>
{% endblock %}
{% block content %}{% block calendrier_content %}{% endblock %}{% endblock %}
```

> Note: Read the current `base.html` first and adjust only the `static` references — the block structure must be preserved exactly as-is.

The two static lines change from `calendrier/calendrier.css` → `htmx_calendar/htmx_calendar.css` and `calendrier/calendrier.js` → `htmx_calendar/htmx_calendar.js`.

- [ ] **Step 2: Update calendar view templates (daily, weekly, monthly, yearly)**

In each of `daily_calendar.html`, `weekly_calendar.html`, `monthly_calendar.html`, `yearly_calendar.html`:

Change:
```django
{% extends "calendrier/base.html" %}
```
to:
```django
{% extends "htmx_calendar/base.html" %}
```

Change:
```django
  {% include "calendrier/modal_form.html" with form=add_event_form %}
```
to:
```django
  {% include "htmx_calendar/modal_form.html" with form=add_event_form %}
```

- [ ] **Step 3: Update `cms_monthly_calendar.html`**

Replace content:
```django
{% load static %}
<link rel="stylesheet" href="{% static 'htmx_calendar/htmx_calendar.css' %}">
<script src="{% static 'htmx_calendar/htmx_calendar.js' %}" defer></script>
{% include "components/monthly_grid.html" %}
```

- [ ] **Step 4: Update `modal_form.html` url tags**

In `htmx_calendar/templates/htmx_calendar/modal_form.html`, replace all `calendrier:` with `htmx_calendar:`:

```
{% url 'calendrier:add_event' ... %}   →   {% url 'htmx_calendar:add_event' ... %}
{% url 'calendrier:delete_event' ... %} →  {% url 'htmx_calendar:delete_event' ... %}
```

- [ ] **Step 5: Update components templates (url namespace)**

In each component template that has `{% url 'calendrier:`, replace `'calendrier:` with `'htmx_calendar:`.

Files to update:
- `components/yearly_grid.html`
- `components/weekly_grid.html`
- `components/daily_grid.html`
- `components/prev.html`
- `components/next.html`
- `components/header_section.html`
- `components/monthly_grid.html`
- `components/mode_toggle.html` — the string concat `'calendrier:'|add:mode` becomes `'htmx_calendar:'|add:mode`

Run the bulk replacement for components directory:
```bash
cd /Users/fekioh/work/django-htmx-calendar/htmx_calendar/templates/components
sed -i '' "s/'calendrier:/'htmx_calendar:/g" *.html
```

Then verify:
```bash
grep -r "calendrier:" /Users/fekioh/work/django-htmx-calendar/htmx_calendar/templates/
```
Expected: no output.

- [ ] **Step 6: Commit**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add htmx_calendar/templates/
git commit -m "refactor: update all template extends/include/url/static refs to htmx_calendar"
```

---

## Task 5: Update Migration Files 0001–0009

All migration dependency tuples `('calendrier', 'XXXX')` and all `to='calendrier.Model'` references must change to `htmx_calendar`.

**Files:**
- Modify: `htmx_calendar/migrations/0001_initial.py` through `0009_add_calendar_plugin_model.py`

- [ ] **Step 1: Bulk replace in migrations directory**

```bash
cd /Users/fekioh/work/django-htmx-calendar/htmx_calendar/migrations
sed -i '' "s/('calendrier',/('htmx_calendar',/g" *.py
sed -i '' 's/("calendrier",/("htmx_calendar",/g' *.py
sed -i '' "s/to='calendrier\./to='htmx_calendar./g" *.py
sed -i '' 's/to="calendrier\./to="htmx_calendar./g' *.py
```

- [ ] **Step 2: Verify replacements**

```bash
grep -n "calendrier" /Users/fekioh/work/django-htmx-calendar/htmx_calendar/migrations/*.py
```

Expected output: only comments or `verbose_name` strings (e.g. French text mentioning "calendrier mensuel") — no `('calendrier',` or `to='calendrier.` patterns.

- [ ] **Step 3: Commit**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add htmx_calendar/migrations/
git commit -m "refactor: update migration dependency tuples from calendrier to htmx_calendar"
```

---

## Task 6: Add Migration 0010 — Rename DB Tables and Content Types

This migration handles existing databases. For fresh databases, Django runs all migrations in order and already creates tables with `htmx_calendar_` prefix, so only the state change matters.

**Files:**
- Create: `htmx_calendar/migrations/0010_rename_app.py`

- [ ] **Step 1: Create the migration**

Create `htmx_calendar/migrations/0010_rename_app.py`:

```python
from django.db import migrations


OLD_APP = "calendrier"
NEW_APP = "htmx_calendar"

MODELS = [
    "boundoccurence",
    "calendar",
    "calendarpluginmodel",
    "event",
    "eventcategory",
    "eventincalendar",
    "eventincalendarcategory",
    "eventoccurrenceoverride",
    "recurrence",
]


def rename_app_in_db(apps, schema_editor):
    db = schema_editor.connection.alias
    # Rename DB tables
    for model_name in MODELS:
        old_table = f"{OLD_APP}_{model_name}"
        new_table = f"{NEW_APP}_{model_name}"
        if old_table in schema_editor.connection.introspection.table_names():
            schema_editor.execute(
                f"ALTER TABLE {old_table} RENAME TO {new_table}"
            )
    # Update content types
    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.using(db).filter(app_label=OLD_APP).update(app_label=NEW_APP)
    # Update migration history so Django doesn't re-run 0001–0009
    MigrationRecorder = apps.get_model("migrations", "Migration")  # noqa — this won't work; use raw SQL
```

> **Correction:** `apps.get_model` cannot reach `django_migrations` (it is not a managed model). Use `RunSQL` instead.

Replace the above with this final version:

```python
from django.db import migrations


OLD_APP = "calendrier"
NEW_APP = "htmx_calendar"


class Migration(migrations.Migration):

    dependencies = [
        ("htmx_calendar", "0009_add_calendar_plugin_model"),
    ]

    operations = [
        # Rename DB tables (only needed for existing databases)
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=f"""
                        ALTER TABLE {OLD_APP}_boundoccurence RENAME TO {NEW_APP}_boundoccurence;
                        ALTER TABLE {OLD_APP}_calendar RENAME TO {NEW_APP}_calendar;
                        ALTER TABLE {OLD_APP}_event RENAME TO {NEW_APP}_event;
                        ALTER TABLE {OLD_APP}_eventcategory RENAME TO {NEW_APP}_eventcategory;
                        ALTER TABLE {OLD_APP}_eventincalendar RENAME TO {NEW_APP}_eventincalendar;
                        ALTER TABLE {OLD_APP}_eventincalendarcategory RENAME TO {NEW_APP}_eventincalendarcategory;
                        ALTER TABLE {OLD_APP}_eventoccurrenceoverride RENAME TO {NEW_APP}_eventoccurrenceoverride;
                        ALTER TABLE {OLD_APP}_recurrence RENAME TO {NEW_APP}_recurrence;
                    """,
                    reverse_sql=f"""
                        ALTER TABLE {NEW_APP}_boundoccurence RENAME TO {OLD_APP}_boundoccurence;
                        ALTER TABLE {NEW_APP}_calendar RENAME TO {OLD_APP}_calendar;
                        ALTER TABLE {NEW_APP}_event RENAME TO {OLD_APP}_event;
                        ALTER TABLE {NEW_APP}_eventcategory RENAME TO {OLD_APP}_eventcategory;
                        ALTER TABLE {NEW_APP}_eventincalendar RENAME TO {OLD_APP}_eventincalendar;
                        ALTER TABLE {NEW_APP}_eventincalendarcategory RENAME TO {OLD_APP}_eventincalendarcategory;
                        ALTER TABLE {NEW_APP}_eventoccurrenceoverride RENAME TO {OLD_APP}_eventoccurrenceoverride;
                        ALTER TABLE {NEW_APP}_recurrence RENAME TO {OLD_APP}_recurrence;
                    """,
                ),
            ],
            state_operations=[
                migrations.AlterModelTable("boundoccurence", None),
                migrations.AlterModelTable("calendar", None),
                migrations.AlterModelTable("event", None),
                migrations.AlterModelTable("eventcategory", None),
                migrations.AlterModelTable("eventincalendar", None),
                migrations.AlterModelTable("eventincalendarcategory", None),
                migrations.AlterModelTable("eventoccurrenceoverride", None),
                migrations.AlterModelTable("recurrence", None),
            ],
        ),
        # Update content type rows
        migrations.RunSQL(
            sql=f"UPDATE django_content_type SET app_label='{NEW_APP}' WHERE app_label='{OLD_APP}'",
            reverse_sql=f"UPDATE django_content_type SET app_label='{OLD_APP}' WHERE app_label='{NEW_APP}'",
        ),
    ]
```

> **Important note — existing databases require 3 steps before `manage.py migrate`:**
>
> **Step A: Back up the database first.**
>
> saint_laurent_s3 (PostgreSQL in Docker):
> ```bash
> docker compose run --rm django python manage.py dumpdata --natural-foreign --natural-primary -o /tmp/backup-pre-rename.json
> # or pg_dump:
> docker compose exec db pg_dump -U $POSTGRES_USER $POSTGRES_DB > backup-pre-rename.sql
> ```
>
> multi_site (same pattern, adjust service name if different):
> ```bash
> docker compose exec db pg_dump -U $POSTGRES_USER $POSTGRES_DB > backup-pre-rename.sql
> ```
>
> **Step B: Update `django_migrations` rows (once, before `migrate`).**
>
> ```sql
> UPDATE django_migrations SET app = 'htmx_calendar' WHERE app = 'calendrier';
> ```
>
> In saint_laurent_s3:
> ```bash
> docker compose run --rm django python manage.py shell -c "from django.db import connection; connection.cursor().execute(\"UPDATE django_migrations SET app='htmx_calendar' WHERE app='calendrier'\")"
> ```
>
> In multi_site: same pattern.
>
> **Step C: Run migrations.**
> ```bash
> python manage.py migrate
> ```
>
> Fresh databases (including test DBs) have no `calendrier` rows — skip Steps A and B.

- [ ] **Step 2: Check the CalendarPluginModel table (CMS-conditional)**

The `calendrier_calendarpluginmodel` table only exists if DjangoCMS is installed. The migration already handles regular tables. If CMS is present, add to the SQL block:

```sql
ALTER TABLE calendrier_calendarpluginmodel RENAME TO htmx_calendar_calendarpluginmodel;
```

And the reverse. Update the migration file accordingly if CMS is in use.

- [ ] **Step 3: Verify migration parses cleanly**

```bash
cd /Users/fekioh/work/django-htmx-calendar
python -c "import htmx_calendar.migrations.0010_rename_app"
```

Actually Django migrations are imported dynamically; check syntax by running:
```bash
python -m py_compile htmx_calendar/migrations/0010_rename_app.py && echo "OK"
```
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add htmx_calendar/migrations/0010_rename_app.py
git commit -m "feat: add migration 0010 to rename DB tables from calendrier to htmx_calendar"
```

---

## Task 7: Update Test Files

**Files:**
- Modify: `htmx_calendar/tests/settings.py`
- Modify: `htmx_calendar/tests/urls.py`
- Modify: `htmx_calendar/tests/conftest.py`
- Modify: `htmx_calendar/tests/test_apps.py`

- [ ] **Step 1: Update `tests/settings.py`**

Change:
```python
    "calendrier",
```
to:
```python
    "htmx_calendar",
```

Change:
```python
ROOT_URLCONF = "calendrier.tests.urls"
```
to:
```python
ROOT_URLCONF = "htmx_calendar.tests.urls"
```

Change:
```python
                "calendrier.context_processors.calendrier",
```
to:
```python
                "htmx_calendar.context_processors.calendrier",
```

- [ ] **Step 2: Update `tests/urls.py`**

Change:
```python
    path("cal/", include("calendrier.urls")),
```
to:
```python
    path("cal/", include("htmx_calendar.urls")),
```

- [ ] **Step 3: Update `tests/conftest.py`**

Change the two imports:
```python
    from calendrier.models import Calendar
```
→
```python
    from htmx_calendar.models import Calendar
```

```python
        from calendrier.models import Event
```
→
```python
        from htmx_calendar.models import Event
```

- [ ] **Step 4: Update `tests/test_apps.py`**

The class is now `HtmxCalendarConfig` (renamed in Task 1). The `__import__` argument and setting path also change. Full replacement:

```python
import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings


def test_ready_accepts_no_setting():
    """No CALENDRIER_PERMISSION_CHECK set — ready() should not raise."""
    from htmx_calendar.apps import HtmxCalendarConfig
    config = HtmxCalendarConfig("htmx_calendar", __import__("htmx_calendar"))
    with override_settings(CALENDRIER_PERMISSION_CHECK=None):
        config.ready()  # should not raise


def test_ready_accepts_valid_callable():
    from htmx_calendar.apps import HtmxCalendarConfig
    config = HtmxCalendarConfig("htmx_calendar", __import__("htmx_calendar"))
    with override_settings(
        CALENDRIER_PERMISSION_CHECK="htmx_calendar.tests.test_apps._good_check"
    ):
        config.ready()  # should not raise


def test_ready_raises_for_bad_module_path():
    from htmx_calendar.apps import HtmxCalendarConfig
    config = HtmxCalendarConfig("htmx_calendar", __import__("htmx_calendar"))
    with pytest.raises(ImproperlyConfigured):
        with override_settings(
            CALENDRIER_PERMISSION_CHECK="htmx_calendar.nonexistent.module.fn"
        ):
            config.ready()


def test_ready_raises_for_non_callable():
    from htmx_calendar.apps import HtmxCalendarConfig
    config = HtmxCalendarConfig("htmx_calendar", __import__("htmx_calendar"))
    with pytest.raises(ImproperlyConfigured):
        with override_settings(
            CALENDRIER_PERMISSION_CHECK="htmx_calendar.tests.test_apps.NOT_CALLABLE"
        ):
            config.ready()


NOT_CALLABLE = "I am a string, not a callable"


def _good_check(user, calendar, action):
    return True
```

- [ ] **Step 5: Run the package test suite**

```bash
cd /Users/fekioh/work/django-htmx-calendar
pytest --no-header -q 2>&1 | tail -20
```

Expected: all tests pass (or the same count as before the rename). No `ModuleNotFoundError: No module named 'calendrier'`.

- [ ] **Step 6: Commit**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add htmx_calendar/tests/
git commit -m "refactor: update test settings, urls, conftest, test_apps for htmx_calendar rename"
```

---

## Task 8: Update saint_laurent_s3

**Files:**
- Modify: `/Users/fekioh/work/saint_laurent_s3/config/settings/base.py`
- Modify: `/Users/fekioh/work/saint_laurent_s3/config/urls.py`
- Rename dir: `saint_laurent_le_minier/templates/calendrier/` → `saint_laurent_le_minier/templates/htmx_calendar/`
- Modify: `saint_laurent_le_minier/templates/htmx_calendar/base.html`
- Modify: `saint_laurent_le_minier/apps/events/management/commands/import_legacy_events.py`
- Modify: `saint_laurent_le_minier/apps/events/tests.py`
- Modify: `tests/e2e/conftest.py`
- Modify: `tests/e2e/test_calendar_js.py`

- [ ] **Step 1: Update `config/settings/base.py`**

Path: `/Users/fekioh/work/saint_laurent_s3/config/settings/base.py`

Change:
```python
    "calendrier",  # mounted from ~/work/django-htmx-calendar via PYTHONPATH
```
to:
```python
    "htmx_calendar",  # mounted from ~/work/django-htmx-calendar via PYTHONPATH
```

Change:
```python
                "calendrier.context_processors.calendrier",
```
to:
```python
                "htmx_calendar.context_processors.calendrier",
```

- [ ] **Step 2: Update `config/urls.py`**

Path: `/Users/fekioh/work/saint_laurent_s3/config/urls.py`

Change:
```python
        path("calendrier/", include("calendrier.urls", namespace="calendrier")),
```
to:
```python
        path("calendrier/", include("htmx_calendar.urls", namespace="htmx_calendar")),
```

(URL path stays `calendrier/` — no SEO change.)

- [ ] **Step 3: Rename template override directory**

```bash
cd /Users/fekioh/work/saint_laurent_s3
git mv saint_laurent_le_minier/templates/calendrier saint_laurent_le_minier/templates/htmx_calendar
```

- [ ] **Step 4: Update `templates/htmx_calendar/base.html`**

Path: `saint_laurent_le_minier/templates/htmx_calendar/base.html`

Change static refs from:
```django
  <link rel="stylesheet" href="{% static 'calendrier/calendrier.css' %}">
```
to:
```django
  <link rel="stylesheet" href="{% static 'htmx_calendar/htmx_calendar.css' %}">
```

```django
  <script src="{% static 'calendrier/calendrier.js' %}" defer></script>
```
to:
```django
  <script src="{% static 'htmx_calendar/htmx_calendar.js' %}" defer></script>
```

(The block references like `{% block calendrier_extra_head %}` are block names defined in the app template and can stay as-is.)

- [ ] **Step 5: Update imports in `import_legacy_events.py`**

Path: `saint_laurent_le_minier/apps/events/management/commands/import_legacy_events.py`

Change:
```python
from calendrier.models import Calendar
from calendrier.models import Event as CalendrierEvent
from calendrier.models import EventInCalendar
```
to:
```python
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event as CalendrierEvent
from htmx_calendar.models import EventInCalendar
```

- [ ] **Step 6: Update imports in `events/tests.py`**

Path: `saint_laurent_le_minier/apps/events/tests.py`

Change:
```python
from calendrier.models import Calendar
from calendrier.models import Event as CalendrierEvent
from calendrier.models import EventInCalendar
```
to:
```python
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event as CalendrierEvent
from htmx_calendar.models import EventInCalendar
```

- [ ] **Step 7: Update `tests/e2e/conftest.py`**

Path: `tests/e2e/conftest.py`

Change:
```python
from calendrier.models import Calendar, Event, EventInCalendar
```
to:
```python
from htmx_calendar.models import Calendar, Event, EventInCalendar
```

- [ ] **Step 8: Update `tests/e2e/test_calendar_js.py`**

Path: `tests/e2e/test_calendar_js.py`

Change:
```python
    js_url = f"{live_server.url}/static/calendrier/calendrier.js"
```
to:
```python
    js_url = f"{live_server.url}/static/htmx_calendar/htmx_calendar.js"
```

Change:
```python
    assert page.locator("script[src*='calendrier.js']").count() > 0, \
        "No <script> tag for calendrier.js found in the page"
```
to:
```python
    assert page.locator("script[src*='htmx_calendar.js']").count() > 0, \
        "No <script> tag for htmx_calendar.js found in the page"
```

And the second occurrence of the script/css locators:
```python
    assert page.locator("script[src*='calendrier.js']").count() > 0,         "No <script> tag for calendrier.js found"
    assert page.locator("link[href*='calendrier.css']").count() > 0,         "No <link> tag for calendrier.css found"
```
→
```python
    assert page.locator("script[src*='htmx_calendar.js']").count() > 0,         "No <script> tag for htmx_calendar.js found"
    assert page.locator("link[href*='htmx_calendar.css']").count() > 0,         "No <link> tag for htmx_calendar.css found"
```

- [ ] **Step 9: Commit saint_laurent_s3 changes**

```bash
cd /Users/fekioh/work/saint_laurent_s3
git add config/settings/base.py config/urls.py \
  saint_laurent_le_minier/templates/ \
  saint_laurent_le_minier/apps/events/management/commands/import_legacy_events.py \
  saint_laurent_le_minier/apps/events/tests.py \
  tests/e2e/conftest.py tests/e2e/test_calendar_js.py
git commit -m "refactor: update saint_laurent_s3 for htmx_calendar app rename"
```

---

## Task 9: Update multi_site

**Files:**
- Modify: `/Users/fekioh/work/multi_site/config/settings/base.py`
- Modify: `/Users/fekioh/work/multi_site/config/urls.py`
- Modify: `/Users/fekioh/work/multi_site/tests/e2e/conftest.py`
- Modify: `/Users/fekioh/work/multi_site/tests/e2e/test_calendar_edit.py`
- Modify: `/Users/fekioh/work/multi_site/multi_site/conftest.py`
- Modify: `/Users/fekioh/work/multi_site/multi_site/sites/renaud/models.py`
- Modify: `/Users/fekioh/work/multi_site/multi_site/sites/renaud/templates/components/monthly_grid.html`
- Modify: `/Users/fekioh/work/multi_site/multi_site/templates/renaud/stages/stages_index.html`
- Modify: `/Users/fekioh/work/multi_site/multi_site/templates/renaud/stages_calendar.html` (if exists)

- [ ] **Step 1: Update `config/settings/base.py`**

Path: `/Users/fekioh/work/multi_site/config/settings/base.py`

Change:
```python
    "calendrier",
```
to:
```python
    "htmx_calendar",
```

Change:
```python
                "calendrier.context_processors.calendrier",
```
to:
```python
                "htmx_calendar.context_processors.calendrier",
```

(Leave `CALENDRIER_PERMISSION_CHECK = "multi_site.apps.core.auth.calendrier_permission_check"` — this references a function in multi_site, not in the calendrier package.)

- [ ] **Step 2: Update `config/urls.py`**

Path: `/Users/fekioh/work/multi_site/config/urls.py`

Change:
```python
    path("calendrier/", include(("calendrier.urls", "calendrier"))),
```
to:
```python
    path("calendrier/", include(("htmx_calendar.urls", "htmx_calendar"))),
```

(URL path stays `calendrier/` — no URL change for existing bookmarks.)

- [ ] **Step 3: Update `tests/e2e/conftest.py`**

Path: `tests/e2e/conftest.py`

Change:
```python
from calendrier.models import Calendar
```
to:
```python
from htmx_calendar.models import Calendar
```

- [ ] **Step 4: Update `tests/e2e/test_calendar_edit.py`**

Path: `tests/e2e/test_calendar_edit.py`

Change:
```python
from calendrier.models import Event
from calendrier.models import EventInCalendar
```
to:
```python
from htmx_calendar.models import Event
from htmx_calendar.models import EventInCalendar
```

(The URL path `f"{live_server.url}/calendrier/{slug}/..."` is the web URL prefix, which stays as `calendrier/` — no change needed there.)

- [ ] **Step 5: Update `multi_site/conftest.py`**

Path: `multi_site/conftest.py`

Change:
```python
from calendrier.models import Event
```
to:
```python
from htmx_calendar.models import Event
```

- [ ] **Step 6: Update `multi_site/sites/renaud/models.py`**

Path: `multi_site/sites/renaud/models.py`

Change:
```python
from calendrier.forms import AddEventForm
from calendrier.models import Calendar
```
to:
```python
from htmx_calendar.forms import AddEventForm
from htmx_calendar.models import Calendar
```

- [ ] **Step 7: Update `sites/renaud/templates/components/monthly_grid.html`**

Path: `multi_site/sites/renaud/templates/components/monthly_grid.html`

Change all `{% url 'calendrier:` to `{% url 'htmx_calendar:`:

```bash
sed -i '' "s/'calendrier:/'htmx_calendar:/g" \
  /Users/fekioh/work/multi_site/multi_site/sites/renaud/templates/components/monthly_grid.html
```

- [ ] **Step 8: Update `templates/renaud/stages/stages_index.html` and `stages_calendar.html`**

Path 1: `multi_site/templates/renaud/stages/stages_index.html`

Change:
```django
    {% include "calendrier/modal_form.html" with form=add_event_form %}
```
to:
```django
    {% include "htmx_calendar/modal_form.html" with form=add_event_form %}
```

Change:
```django
       hx-get="{% url 'calendrier:monthly' calendar_slug='stages' %}"
```
to:
```django
       hx-get="{% url 'htmx_calendar:monthly' calendar_slug='stages' %}"
```

Path 2: `multi_site/templates/renaud/stages_calendar.html`

Same two substitutions — `calendrier/modal_form.html` → `htmx_calendar/modal_form.html` and `'calendrier:monthly'` → `'htmx_calendar:monthly'`.

- [ ] **Step 9: Commit multi_site changes**

```bash
cd /Users/fekioh/work/multi_site
git add config/settings/base.py config/urls.py \
  tests/e2e/conftest.py tests/e2e/test_calendar_edit.py \
  multi_site/conftest.py \
  multi_site/sites/renaud/models.py \
  multi_site/sites/renaud/templates/ \
  multi_site/templates/renaud/
git commit -m "refactor: update multi_site for htmx_calendar app rename"
```

---

## Task 10: Final Verification

- [ ] **Step 1: Run package unit tests**

```bash
cd /Users/fekioh/work/django-htmx-calendar
pytest --no-header -q 2>&1 | tail -20
```

Expected: all tests pass.

- [ ] **Step 2: Check for any remaining `calendrier` string in package source**

```bash
grep -rn "calendrier" /Users/fekioh/work/django-htmx-calendar/htmx_calendar \
  --include="*.py" --include="*.html" --include="*.css" --include="*.js" \
  | grep -v "__pycache__" | grep -v ".pyc" \
  | grep -v "# \|verbose_name\|mensuel\|CalendrierEvent\|help_text"
```

Expected: no output (remaining hits should only be French prose or variable names internal to multi_site).

- [ ] **Step 3: Check for remaining `calendrier` string in host projects**

```bash
grep -rn "from calendrier\|import calendrier\|\"calendrier\"\|'calendrier'" \
  /Users/fekioh/work/saint_laurent_s3 \
  /Users/fekioh/work/multi_site \
  --include="*.py" --include="*.html" \
  | grep -v ".pyc" | grep -v "# \|CalendrierEvent\|calendrier_permission_check\|calendrier mensuel\|calendrier/'"
```

Expected: only comments or internal variable names, no module imports.

- [ ] **Step 4: Confirm migration check passes in package test settings**

```bash
cd /Users/fekioh/work/django-htmx-calendar
python -m django check --settings=htmx_calendar.tests.settings 2>&1
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 5: Final commit for the plan doc**

```bash
cd /Users/fekioh/work/django-htmx-calendar
git add docs/superpowers/plans/2026-05-25-rename-app-label.md
git commit -m "docs: add rename app label implementation plan"
```
