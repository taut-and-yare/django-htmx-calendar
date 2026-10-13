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
| djangocms | `python manage.py runserver --settings=sandbox.djangocms.settings` | `/fr/cal/demo/monthly/` · `/admin/` · CMS toolbar |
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
