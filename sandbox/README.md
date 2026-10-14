# Sandbox apps

Minimal Django projects for manual testing and development of
django-htmx-calendar. None of them ships in the package.

## Quick start

```bash
make dev             # create .venv, migrate and seed the plain and Wagtail sandboxes
make serve           # plain sandbox
make serve-wagtail   # Wagtail sandbox
make check-sandbox   # request the calendar and post an event in both
```

To log in, create a user first:

```bash
.venv/bin/python manage.py createsuperuser --settings=sandbox.plain.settings
```

| Sandbox | Key URLs |
|---|---|
| plain | `/cal/demo/monthly/` · `/admin/` |
| wagtail | `/cal/demo/monthly/` · `/wagtail/` · `/admin/` |

## The calendar is unstyled here

The sandbox base templates load Bootstrap, and the calendar's templates are
written with Tailwind CSS 4 utility classes, so the grids render without
their layout. The event form is the exception: the package stylesheet styles
it. Making the sandboxes show the calendar styled is planned with the
package's styling work.

## Settings inheritance

```
tests/settings/base.py       ← sandbox/plain/settings.py
tests/settings/wagtail.py    ← sandbox/wagtail/settings.py
tests/settings/cms.py        ← sandbox/djangocms/settings.py   (frozen)
```

Sandbox settings override `DATABASES` (file-based SQLite), `ROOT_URLCONF` and
`DEBUG`, and add `django.contrib.messages` with its middleware and context
processor.

## django CMS sandbox (frozen)

django CMS support is not maintained at present. Its sandbox is kept but is
not part of `make dev`:

```bash
make setup-cms   # install the cms extra, migrate and seed
make serve-cms   # /fr/cal/demo/monthly/
```

## Database files

Each sandbox writes to its own git-ignored SQLite file:
`sandbox/plain/db.sqlite3`, `sandbox/wagtail/db.sqlite3`,
`sandbox/djangocms/db.sqlite3`.
