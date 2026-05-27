# Test & Development Architecture Design

_Date: 2026-05-27_

## Goal

Restructure the development and testing architecture for `django-htmx-calendar` to support:

- Fast, isolated core tests (no CMS/Wagtail deps required)
- Integration tests for optional CMS/Wagtail support
- Version-matrix testing via tox
- Lightweight manual preview environments (sandbox apps)
- Clean packaging with minimal runtime dependencies

---

## Directory Layout

```
django-htmx-calendar/
├── htmx_calendar/              ← package (tests/ subdirectory removed after migration)
│
├── tests/                      ← new test root
│   ├── conftest.py             ← all shared fixtures
│   ├── urls.py                 ← test URL configuration (moved from htmx_calendar/tests/)
│   ├── settings/
│   │   ├── base.py             ← Django 5.2 + htmx_calendar only; no CMS/Wagtail
│   │   ├── cms.py              ← from .base import *; adds CMS apps and settings
│   │   └── wagtail.py          ← from .base import *; adds Wagtail apps and settings
│   ├── core/                   ← no CMS/Wagtail deps required
│   │   ├── test_apps.py
│   │   ├── test_calendar_utils.py
│   │   ├── test_context_processors.py
│   │   ├── test_forms.py
│   │   ├── test_models.py
│   │   ├── test_permissions.py
│   │   ├── test_services.py
│   │   └── test_views.py
│   └── integration/
│       ├── cms/
│       │   └── test_cms_plugins.py
│       └── wagtail/
│           └── test_wagtail.py
│
├── sandbox/
│   ├── plain/                  ← bare Django + htmx_calendar
│   │   ├── manage.py
│   │   └── settings.py
│   ├── cms/                    ← django CMS demo project
│   │   ├── manage.py
│   │   └── settings.py
│   └── wagtail/               ← Wagtail demo project
│       ├── manage.py
│       └── settings.py
│
├── tox.ini
├── pytest.ini
└── pyproject.toml
```

---

## Settings Architecture

### `tests/settings/base.py`

Slimmed down from the current monolithic `htmx_calendar/tests/settings.py`. Contains only what the core app needs:

- `django.contrib.contenttypes`, `auth`, `admin`, `sessions`, `sites`, `staticfiles`
- `crispy_forms`, `crispy_bootstrap5`
- `recurrence`
- `htmx_calendar`

No `treebeard`, `menus`, `cms`, `modelcluster`, `taggit`, or any Wagtail app.

Key settings carried over unchanged:
- `DATABASES` — SQLite in-memory
- `SITE_ID = 1`
- `ROOT_URLCONF = "tests.urls"`
- `CALENDRIER_BASE_TEMPLATE = "htmx_calendar/tests/test_base.html"` (template lives inside the package; path still resolves correctly)
- `CRISPY_TEMPLATE_PACK = "bootstrap5"`
- `CMS_CONFIRM_VERSION4` removed (CMS-only setting)

### `tests/settings/cms.py`

```python
from .base import *

INSTALLED_APPS = INSTALLED_APPS + [
    "treebeard",
    "menus",
    "cms",
]

CMS_CONFIRM_VERSION4 = True
CMS_TEMPLATES = [("base.html", "Default")]
```

### `tests/settings/wagtail.py`

```python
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
]
```

> **Verification needed before implementation:** confirm the exact Wagtail INSTALLED_APPS list required for `wagtail_hooks.py` and `wagtail_blocks.py` to load without error. The current monolithic settings list is the starting point.

---

## pytest.ini

```ini
[pytest]
DJANGO_SETTINGS_MODULE = tests.settings.base
testpaths = tests/core
addopts = --reuse-db
```

`testpaths = tests/core` serves two purposes: it is the migration gate (making `htmx_calendar/tests/` invisible to pytest immediately, without touching any file inside it) and it prevents bare `pytest` from collecting `tests/integration/`, which would fail against the base settings due to missing CMS/Wagtail apps in `INSTALLED_APPS`. Integration tests are always run explicitly — either via tox or with `pytest tests/integration/cms/ --ds=tests.settings.cms`.

---

## tox.ini

```ini
[tox]
envlist =
    py311-django52-core
    py311-django52-cms5
    py311-django52-wagtail7

[testenv]
deps = .[dev]
commands = pytest tests/core/ {posargs}

[testenv:py311-django52-cms5]
deps =
    .[dev,cms]
    django-cms>=5.0,<6
setenv =
    DJANGO_SETTINGS_MODULE = tests.settings.cms
commands = pytest tests/integration/cms/ {posargs}

[testenv:py311-django52-wagtail7]
deps =
    .[dev,wagtail]
    wagtail>=7.0,<8
setenv =
    DJANGO_SETTINGS_MODULE = tests.settings.wagtail
commands = pytest tests/integration/wagtail/ {posargs}
```

Notes:
- Core env inherits `DJANGO_SETTINGS_MODULE` from `pytest.ini` — no override needed.
- `{posargs}` on all envs enables targeted runs: `tox -e py311-django52-core -- -k "services"`.
- `cms4` env is intentionally omitted for now; can be added later as a row.

---

## `pyproject.toml` Changes

```toml
[project]
requires-python = ">=3.11"
dependencies = [
    "Django>=5.2",
    "django-recurrence>=1.11",
    "django-crispy-forms>=2.0",
    "Pillow>=9.0",
]

[project.optional-dependencies]
cms = ["django-cms>=5.0,<6"]
wagtail = ["wagtail>=7.0,<8"]
dev = [
    "pytest",
    "pytest-django",
    "pytest-cov",
    "tox",
    "crispy-bootstrap5",
    "django-cms>=5.0,<6",
    "wagtail>=7.0,<8",
]
```

Changes from current state:
- `Django>=4.2` → `Django>=5.2` (narrows to what is actually tested)
- `django-cms>=4.1` → `django-cms>=5.0,<6` in both `[cms]` and `[dev]`
- `wagtail>=5.0` → `wagtail>=7.0,<8` in both `[wagtail]` and `[dev]`
- `pytest-cov` and `tox` added to `[dev]`
- `crispy-bootstrap5` stays in `[dev]` only — not a runtime dependency

> **Verification needed:** confirm exact package names for any additional CMS 5.x or Wagtail 7.x dependencies not currently listed (e.g. crispy packs, image libraries).

---

## Test File Classification

### Move to `tests/core/` — fix violations in transit

| File | Violations to fix |
|------|------------------|
| `test_calendar_utils.py` | None — move as-is |
| `test_forms.py` | None significant — move as-is |
| `test_services.py` | None — move as-is |
| `test_context_processors.py` | `RequestFactory` used directly → use `rf` fixture; `override_settings` context manager → `settings` fixture |
| `test_apps.py` | `override_settings` context managers → `settings` fixture |
| `test_models.py` | In-function imports (`from htmx_calendar.models import ...` inside test bodies) → move to top of file |
| `test_permissions.py` | `RequestFactory` used directly → `rf` fixture; in-function imports (`from django.http import HttpResponse`, `from django.http import Http404`) → move to top |
| `test_views.py` | `override_settings` used as context manager throughout → `settings` fixture (most involved migration) |

### Move to `tests/integration/` — remove skip guards

| File | Destination | Change |
|------|-------------|--------|
| `test_cms_plugins.py` | `tests/integration/cms/` | Remove `HAS_CMS` guard and `pytest.skip` — CMS presence is guaranteed by `tests.settings.cms` |
| `test_wagtail.py` | `tests/integration/wagtail/` | Remove `try/except ImportError/RuntimeError` guards — Wagtail presence is guaranteed by `tests.settings.wagtail` |

### Shared fixtures

`htmx_calendar/tests/conftest.py` → `tests/conftest.py` as-is. All fixtures (`event_factory`, `calendar`, `staff_user`, `site`, `django_site1`, `django_site2`, `other_site`, `site_editor`, `regular_user`) are CMS/Wagtail-agnostic and apply to all three tiers.

### Nothing to remove

No existing test is obsolete. The existing test audit (`htmx_calendar/.claude/test_audit.md`) identifies gaps to fill as future additions, not removals.

---

## Migration Strategy

### Phase 0 — Structural setup (one commit)

1. Create `tests/` skeleton: `__init__.py`, `settings/__init__.py`, `settings/base.py`, `settings/cms.py`, `settings/wagtail.py`, `conftest.py` (copy from old location), `urls.py` (copy from old location), empty `core/` and `integration/cms/` and `integration/wagtail/` directories. The `__init__.py` files are required: `tests/__init__.py` makes `tests` importable as a module (needed for `DJANGO_SETTINGS_MODULE = tests.settings.base`), and `tests/settings/__init__.py` enables the relative import `from .base import *` in the CMS and Wagtail settings files.
2. Update `pytest.ini`: set `testpaths = tests` and `DJANGO_SETTINGS_MODULE = tests.settings.base`. At this point pytest collects nothing from `tests/` (no test files yet) and silently ignores `htmx_calendar/tests/`.
3. Add `tox.ini`.
4. Update `pyproject.toml`.
5. Verify `pytest` exits with "no tests ran" (not an error).

### Phase 1 — Core file migrations (one commit per file)

Migrate in this order (easiest first):

1. `test_calendar_utils.py` — no DB, no violations
2. `test_context_processors.py` — no DB, minor fixture fixes
3. `test_apps.py` — no DB, `settings` fixture fixes
4. `test_models.py` — DB, fix in-function imports
5. `test_forms.py` — DB, no violations
6. `test_services.py` — DB, no violations
7. `test_permissions.py` — DB, `rf` fixture + import fixes
8. `test_views.py` — DB, `settings` fixture migration (most involved)

Per-file process:
- Write new file in `tests/core/` with violations fixed
- Run `pytest tests/core/<file>` and confirm green
- Delete file from `htmx_calendar/tests/`
- Commit

### Phase 2 — Integration file migrations (one commit per file)

9. `test_cms_plugins.py` → `tests/integration/cms/`, remove skip guards, run with `DJANGO_SETTINGS_MODULE=tests.settings.cms`
10. `test_wagtail.py` → `tests/integration/wagtail/`, remove guards, run with `DJANGO_SETTINGS_MODULE=tests.settings.wagtail`

### Phase 3 — Cleanup

- Delete `htmx_calendar/tests/` directory (now empty)
- Verify full `pytest` run and `tox` run both pass

### Phase 4 — Sandbox apps (separate, after tests complete)

Create three minimal sandbox projects under `sandbox/`. Each needs a `manage.py`, `settings.py` with the relevant INSTALLED_APPS, minimal URL config, and a home page template. Scope and seed data TBD when this phase begins.

---

## Out of Scope

- Adding the test gaps identified in `test_audit.md` (edit/delete view coverage, RRULE tests, DST tests) — those are additions; this spec is about restructuring.
- Sandbox app content beyond the minimal runnable skeleton.
- CI configuration (GitHub Actions, etc.) — can be added once tox is confirmed working locally.
- Django version matrix expansion beyond 5.2.
