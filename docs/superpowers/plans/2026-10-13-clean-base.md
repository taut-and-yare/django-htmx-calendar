# Release 0.4.0 (clean base) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce release 0.4.0 of django-htmx-calendar: one line of history, a declared and tested support range, no django-cotton, no django-crispy-forms, and six small fixes.

**Architecture:** The published 0.3.1 branch becomes the trunk and local `main`'s test layout and tooling are merged into it on a new branch `release/0.4.0`. Cotton components become plain templates under `htmx_calendar/components/` pulled in with `{% include %}`; a temporary set of saved renders proves the conversion changes no markup. The event form becomes a plain `ModelForm` laid out by package templates and styled by the package stylesheet.

**Tech Stack:** Python 3.12 to 3.14, Django 5.2 to 6.1, Wagtail 7.0 to 8.0 (optional), django-recurrence, pytest with pytest-django, tox, GitHub Actions, hatchling.

**Spec:** `docs/superpowers/specs/2026-10-13-clean-base-design.md`. Read it before starting. Section numbers below (for example "spec 4.3") refer to it.

## Global Constraints

- All work happens on branch `release/0.4.0`. Never commit to `main`.
- Never push, tag, publish to PyPI, or delete a branch. Those are the owner's steps.
- No commit is rewritten: no rebase, no amend of a commit already made in an earlier task, no force.
- Supported range: Python `>=3.12`; `Django>=5.2`; `wagtail>=7.0` (extra). Lower bounds only, no upper caps.
- Declared means tested. If a tox environment fails for a reason outside this package, stop, report the failing output to the owner, and do not skip tests or mark them as expected failures.
- django CMS is frozen: do not edit `htmx_calendar/cms_plugins.py`, `tests/integration/cms/`, `tests/settings/cms.py` or `sandbox/djangocms/`. The single allowed edit is the include path in `cms_monthly_calendar.html` (Task 3).
- Test conventions from `CLAUDE.md`: use pytest-django fixtures (`client`, `rf`, `settings`), never `override_settings` or a hand-built `RequestFactory`/`Client` in tests; all imports at module top level.
- The JavaScript hooks of the event form are a contract and must survive unchanged: `data-cal-event-form`, `data-cal-hide-if-unavail`, `data-cal-show-if-recurrent`, `data-cal-duration`, `data-cal-duration-val`, `data-cal-duration-unit`, and the field names `event_type`, `unavailability`, `title`, `duration`.
- Setting names keep their `CALENDRIER_` prefix. Do not rename anything not named in this plan.

## Review Focus

Conditions the spec implies but does not spell out as tests. Each has a test in the task named.

1. **A host with CSRF protection posts the event form.** crispy emitted the CSRF token; the new template must emit it too. Django's test client does not enforce CSRF, so a missing token passes the suite and fails in production. Test in Task 4 (token in the rendered form) and Task 7 (`check_sandbox` posts with CSRF checks on).
2. **An editor edits an event that already has a photo and uploads nothing new.** The current photo must be shown and kept. Test in Task 4.
3. **A user who may view but not edit opens an event's edit form.** It must render read-only, with no Save or Delete button. Test in Task 4.
4. **A title containing HTML characters.** It must stay escaped through the new includes. Test in Task 3.
5. **Exactly two events on a day, and three.** Two show no overflow line; three show the singular form ("+1 autre" in French), four the plural. Test in Task 5.

## Execution notes for this machine

- Run shell commands one at a time. Do not chain them with `&&`. Stop at the first failure and report it.
- A shell hook rewrites commands through a tool called `rtk`, which can misreport pytest output as "No tests collected". If a pytest result looks wrong, rerun it as `rtk proxy .venv/bin/python -m pytest <args>`.
- Before deleting any untracked or git-ignored path (Task 2 replaces `.venv`), list what will be deleted and ask the owner to confirm.
- `python3.12`, `python3.13` and `python3.14` are on the path.
- Several checks are `grep` commands whose expected result is "no output" or a count of `0`. `grep` exits with status 1 when it finds nothing. For those checks that is the passing result.

## File structure

Created:

| Path | Responsibility |
|---|---|
| `tests/templates/tests/base.html` | Base template for tests (moved out of the package) |
| `tests/core/permission_checks.py` | Permission callables used by tests (moved) |
| `tests/core/test_templatetags.py` | Tests for `calendar_can` (moved, converted) |
| `tests/core/test_rendering.py` | Lasting render tests for the four views |
| `tests/core/test_event_form_rendering.py` | Tests for the form templates |
| `tests/core/test_i18n.py` | Tests for French strings and per-request names |
| `.github/workflows/tests.yml` | CI: the six tox environments |
| `htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html` | A day's event list and overflow line (the former slot content) |
| `htmx_calendar/templates/htmx_calendar/components/event_form_fields.html` | Layout of the event form |
| `htmx_calendar/templates/htmx_calendar/components/form_field.html` | One form field: label, widget, help, errors |
| `htmx_calendar/templates/htmx_calendar/components/duration_field.html` | The duration widget |
| `sandbox/management/commands/check_sandbox.py` | Checks a sandbox serves the calendar and the form |

Moved: every file of `htmx_calendar/templates/components/` to `htmx_calendar/templates/htmx_calendar/components/` (spec 4.5 has the table).

Deleted: `htmx_calendar/tests/`, `htmx_calendar/templates/components/calendar_page.html`, `htmx_calendar/templates/components/day_events.html`, `htmx_calendar/templates/htmx_calendar/tests/`.

Temporary (created in Task 3 and deleted in Task 3): `tests/core/test_conversion_renders.py`, `tests/core/golden/`.

---

### Task 1: Join the two lines of history

**Files:**
- Create: `tests/templates/tests/base.html`, `tests/core/helpers.py`
- Modify: `.gitignore`, `tests/core/test_views.py`, `tests/core/permission_checks.py`, `tests/core/test_templatetags.py`, `tests/settings/base.py`
- Delete: `htmx_calendar/tests/test_views.py`, `htmx_calendar/templates/htmx_calendar/tests/test_base.html`

**Interfaces:**
- Consumes: branch `feat/calendar-renaud-launch` at `2748d0d`; local `main`.
- Produces: branch `release/0.4.0`. Module `tests/core/helpers.py` with `one_off_data(title) -> dict`, `png_upload(name="photo.png") -> SimpleUploadedFile`, `post_add_event(client, calendar, data) -> HttpResponse`, `linked_event(event_factory, calendar, status=EventInCalendar.Status.PUBLISHED, **kwargs) -> Event`, `event_url(name, calendar, event) -> str`. Constants `GRANT_ALL`, `GRANT_ADD_ONLY` in `tests/core/test_views.py`. Test base template `tests/base.html` with blocks `extra_head`, `modal`, `content`.

- [ ] **Step 1: Check the starting state**

Run: `git status --short`
Expected: no output.

Run: `git rev-parse --short feat/calendar-renaud-launch`
Expected: `2748d0d`

Run: `git branch --show-current`
Expected: `main`

- [ ] **Step 2: Create the work branch at the released tip**

Run: `git switch -c release/0.4.0 feat/calendar-renaud-launch`
Expected: `Switched to a new branch 'release/0.4.0'`

- [ ] **Step 3: Merge `main`**

Run: `git merge main`
Expected: the merge stops with conflicts in exactly these four paths:

```
.gitignore
htmx_calendar/tests/test_views.py
tests/core/permission_checks.py
tests/core/test_templatetags.py
```

If the conflict list differs, stop and report it.

- [ ] **Step 4: Take the released line's version of the four doc and packaging files**

`README.md` and `pyproject.toml` merge without conflict but as a mixture. Spec 4.1 says the released line wins.

Run: `git checkout feat/calendar-renaud-launch -- README.md pyproject.toml CHANGELOG.md ROADMAP.md`

- [ ] **Step 5: Resolve `.gitignore`**

Replace the file's content with:

```gitignore
__pycache__/
*.py[cod]
*.egg-info/
dist/
build/
.pytest_cache/
.mypy_cache/
*.sqlite3
.venv/
venv/

# Sandbox databases and media
sandbox/plain/db.sqlite3
sandbox/djangocms/db.sqlite3
sandbox/wagtail/db.sqlite3
sandbox/plain/media/
sandbox/djangocms/media/
sandbox/wagtail/media/
```

Run: `git add .gitignore`

- [ ] **Step 6: Port the released line's additions to `test_views.py`**

The released line appended helpers and fourteen tests to the old file. `main` had already migrated the rest of that file to `tests/core/test_views.py`.

Print the block to port:

Run: `git show feat/calendar-renaud-launch:htmx_calendar/tests/test_views.py`

The block starts at the comment line `# add_event_view: recurrence, status, photo` (three-line banner, about line 560) and runs to the end of the file. It holds five helper functions and fourteen tests.

The five helpers go into a new module, `tests/core/helpers.py`, without their leading underscore, so later test files can share them:

```python
"""Helpers shared by the view and form tests."""

from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from htmx_calendar.forms import EVENT_TYPE_ONE_OFF
from htmx_calendar.models import EventInCalendar


def one_off_data(title):
    return {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": title,
        "dtstart": "2026-03-02T10:00",
        "duration": 60,
    }


def png_upload(name="photo.png"):
    buffer = BytesIO()
    Image.new("RGB", (2, 2)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def post_add_event(client, calendar, data):
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})
    return client.post(url, data=data)


def linked_event(
    event_factory,
    calendar,
    status=EventInCalendar.Status.PUBLISHED,
    **kwargs,
):
    event = event_factory(site=calendar.site, **kwargs)
    EventInCalendar.objects.create(event=event, calendar=calendar, status=status)
    return event


def event_url(name, calendar, event):
    return reverse(
        f"htmx_calendar:{name}",
        kwargs={"calendar_slug": calendar.slug, "event_pk": event.pk},
    )
```

Append the fourteen tests (not the helper definitions) to `tests/core/test_views.py`, then apply the three rules below.

Replace the import block at the top of `tests/core/test_views.py` with:

```python
from datetime import date
from datetime import datetime
from datetime import timedelta
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone
from recurrence import WEEKLY
from recurrence import Recurrence
from recurrence import Rule

from htmx_calendar.forms import EVENT_TYPE_ONE_OFF
from htmx_calendar.forms import EVENT_TYPE_RECURRENT
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from htmx_calendar.services import occurrences_for_calendar_between
from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import png_upload
from tests.core.helpers import post_add_event

FEBRUARY = 2
WEEKS_IN_WINDOW = 3
GRANT_ALL = "tests.core.permission_checks.grant_all"
GRANT_ADD_ONLY = "tests.core.permission_checks.grant_add_only"
```

Rule 1. In the appended tests, every call to `_one_off_data`, `_png_upload`, `_post_add_event`, `_linked_event` and `_event_url` drops its leading underscore.

Rule 2. Every test that contained `with override_settings(SITE_ID=X):`, or that calls `post_add_event`, takes the `settings` fixture, sets `settings.SITE_ID` as its first statement, and loses the `with` block (dedent its body). Before:

```python
@pytest.mark.django_db
def test_delete_event_view_deletes_event(client, calendar, staff_user, event_factory):
    event = _linked_event(event_factory, calendar)
    client.force_login(staff_user)

    with override_settings(SITE_ID=calendar.site_id):
        resp = client.post(_event_url("delete_event", calendar, event))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert not Event.objects.filter(pk=event.pk).exists()
```

After:

```python
@pytest.mark.django_db
def test_delete_event_view_deletes_event(
    client,
    calendar,
    staff_user,
    event_factory,
    settings,
):
    settings.SITE_ID = calendar.site_id
    event = linked_event(event_factory, calendar)
    client.force_login(staff_user)

    resp = client.post(event_url("delete_event", calendar, event))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert not Event.objects.filter(pk=event.pk).exists()
```

Rule 3. `test_event_detail_view_returns_404_from_other_site` is the one test whose site differs: it sets `settings.SITE_ID = other_site.id`.

The fourteen tests that must exist afterwards:

```
test_add_event_view_post_recurrent_stores_rule
test_add_event_view_publishes_when_user_may_publish
test_add_event_view_is_pending_when_user_may_not_publish
test_add_event_view_post_stores_photo
test_edit_event_view_post_returns_403_without_permission
test_delete_event_view_deletes_event
test_delete_event_view_returns_403_without_permission
test_delete_event_view_returns_404_for_event_in_other_calendar
test_event_detail_view_shows_published_event_to_anonymous
test_event_detail_view_hides_unpublished_event_from_anonymous
test_event_detail_view_shows_unpublished_event_to_editor
test_event_detail_view_returns_404_from_other_site
test_event_detail_view_uses_clicked_occurrence_start
test_event_detail_view_ignores_invalid_start
```

Then remove the old file from the merge:

Run: `git rm htmx_calendar/tests/test_views.py`

Run: `git add tests/core/test_views.py tests/core/helpers.py`

- [ ] **Step 7: Check the port left no `override_settings` and no private helper names**

Run: `grep -c "override_settings" tests/core/test_views.py`
Expected: `0`

Run: `grep -c -e "_one_off_data" -e "_png_upload" -e "_post_add_event" -e "_linked_event" -e "_event_url" tests/core/test_views.py`
Expected: `0`

- [ ] **Step 8: Resolve `tests/core/permission_checks.py`**

The merge placed the file at its new path. Its content needs no change:

```python
"""Permission callables for tests that override ``CALENDRIER_PERMISSION_CHECK``."""

from htmx_calendar.permissions import ACTION_ADD_EVENT
from htmx_calendar.permissions import ACTION_VIEW


def grant_all(user, calendar, action):  # noqa: ARG001
    """Allow every action, whatever the user's staff status."""
    return True


def grant_add_only(user, calendar, action):  # noqa: ARG001
    """Allow viewing and adding events, but not publishing or editing them."""
    return action in {ACTION_VIEW, ACTION_ADD_EVENT}
```

Run: `git add tests/core/permission_checks.py`

- [ ] **Step 9: Resolve and convert `tests/core/test_templatetags.py`**

Replace its content with (the `rf` fixture replaces the hand-built `RequestFactory`):

```python
import pytest
from django.contrib.auth.models import AnonymousUser
from django.template import Context
from django.template import Template

CAN_ADD_TEMPLATE = (
    '{% load cal_tags %}{% calendar_can calendar "add_event" as can_add %}{{ can_add }}'
)


def _render(context):
    return Template(CAN_ADD_TEMPLATE).render(Context(context))


def _render_for(rf, user, calendar):
    request = rf.get("/")
    request.user = user
    return _render({"request": request, "calendar": calendar})


@pytest.mark.django_db
def test_calendar_can_is_true_for_staff(rf, calendar, staff_user):
    assert _render_for(rf, staff_user, calendar) == "True"


@pytest.mark.django_db
def test_calendar_can_is_false_for_non_staff(rf, calendar, regular_user):
    assert _render_for(rf, regular_user, calendar) == "False"


@pytest.mark.django_db
def test_calendar_can_is_false_for_anonymous(rf, calendar):
    assert _render_for(rf, AnonymousUser(), calendar) == "False"


@pytest.mark.django_db
def test_calendar_can_is_false_without_request(calendar):
    assert _render({"calendar": calendar}) == "False"
```

Run: `git add tests/core/test_templatetags.py`

- [ ] **Step 10: Check nothing is left unmerged and the old test directory is gone**

Run: `git status --short`
Expected: no line starts with `UU`, `AA`, `DU` or `UD`.

Run: `git ls-files htmx_calendar/tests`
Expected: no output.

- [ ] **Step 11: Run the suites before committing the merge**

Run: `make test-core`
Expected: all tests pass, 0 failed.

Run: `make test-wagtail`
Expected: 2 passed.

Run: `.venv/bin/python -m pytest tests/core/test_views.py -q -k "event_detail or delete_event or stores_photo or may_publish or may_not_publish or recurrent_stores_rule or returns_403_without_permission"`
Expected: 14 passed.

If a test of `main`'s suite fails against the 0.3.1 code, stop and report it; do not edit package code in this task.

- [ ] **Step 12: Commit the merge**

```bash
git commit -m "merge: join the released 0.3.1 line with main's test layout and tooling"
```

- [ ] **Step 13: Move the test base template out of the package**

Run: `mkdir -p tests/templates/tests`

Run: `git mv htmx_calendar/templates/htmx_calendar/tests/test_base.html tests/templates/tests/base.html`

Replace the moved file's content with (the package's `base.html` fills `extra_head`, `modal` and `content`):

```html
<!DOCTYPE html>
<html>
<head>{% block extra_head %}{% endblock %}</head>
<body>
{% block modal %}{% endblock %}
{% block content %}{% endblock %}
</body>
</html>
```

In `tests/settings/base.py`, add at the top of the file:

```python
from pathlib import Path
```

change the `TEMPLATES` entry `"DIRS": [],` to:

```python
        "DIRS": [Path(__file__).resolve().parent.parent / "templates"],
```

and change the last setting to:

```python
CALENDRIER_BASE_TEMPLATE = "tests/base.html"
```

Run: `grep -rn "test_base" tests htmx_calendar sandbox --include=*.py --include=*.html`
Expected: no output. If a test still names the old template, change it to `tests/base.html`.

- [ ] **Step 14: Run the suites and commit**

Run: `make test-core`
Expected: all pass.

Run: `make test-wagtail`
Expected: 2 passed.

```bash
git add -A tests htmx_calendar/templates
git commit -m "test: move the test base template out of the package"
```

---

### Task 2: Extras, declared range, tox, CI

**Files:**
- Modify: `pyproject.toml`, `tox.ini`, `Makefile`, `.gitignore`
- Create: `.github/workflows/tests.yml`

**Interfaces:**
- Consumes: the branch from Task 1.
- Produces: extras `test`, `wagtail`, `cms`, `dev`; tox environments `py312-dj52`, `py313-dj60`, `py314-dj61`, `py312-dj52-wagtail70`, `py312-dj60-wagtail73`, `py314-dj60-wagtail80`; make targets `test`, `test-core`, `test-wagtail`, `test-matrix`, `setup-cms`, `test-cms`, `serve-cms`. A Python 3.12 `.venv`.

- [ ] **Step 1: Rewrite `pyproject.toml`**

django-cotton, django-crispy-forms and crispy-bootstrap5 stay for now; Tasks 3 and 4 remove them. The version stays 0.3.1 until Task 8.

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "django-htmx-calendar"
version = "0.3.1"
description = "A reusable Django calendar app with HTMX-powered navigation and recurring events."
readme = "README.md"
requires-python = ">=3.12"
license = { text = "MIT" }
authors = [{ name = "Taut and Yare", email = "dev@yare.fr" }]
classifiers = [
    "Framework :: Django",
    "Framework :: Django :: 5.2",
    "Framework :: Django :: 6.0",
    "Framework :: Django :: 6.1",
    "Framework :: Wagtail",
    "Framework :: Wagtail :: 7",
    "Framework :: Wagtail :: 8",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Programming Language :: Python :: 3.14",
]
dependencies = [
    "Django>=5.2",
    "django-recurrence>=1.14",
    "django-crispy-forms>=2.0",
    "django-cotton>=2.6",
    "Pillow>=9.0",
]

[project.optional-dependencies]
wagtail = ["wagtail>=7.0"]
# Frozen: the django CMS plugin is not maintained or tested at present.
cms = ["django-cms>=5.0"]
test = [
    "pytest",
    "pytest-django",
    "pytest-cov",
    "crispy-bootstrap5",
]
dev = [
    "django-htmx-calendar[test,wagtail]",
    "tox",
]

[project.urls]
Repository = "https://github.com/taut-and-yare/django-htmx-calendar"

[tool.hatch.build.targets.wheel]
packages = ["htmx_calendar"]

[tool.ruff]
line-length = 88
target-version = "py312"
```

- [ ] **Step 2: Rewrite `tox.ini`**

```ini
[tox]
requires = tox>=4
envlist =
    py312-dj52
    py313-dj60
    py314-dj61
    py312-dj52-wagtail70
    py312-dj60-wagtail73
    py314-dj60-wagtail80

# Core environments: neither Wagtail nor django CMS is installed.
[testenv]
package = editable
extras = test
deps =
    dj52: Django>=5.2,<5.3
    dj60: Django>=6.0,<6.1
    dj61: Django>=6.1,<6.2
setenv =
    DJANGO_SETTINGS_MODULE = tests.settings.base
commands = pytest tests/core {posargs}

# Shared by the Wagtail environments: the core tests run there too.
[wagtail]
extras =
    test
    wagtail
setenv =
    DJANGO_SETTINGS_MODULE = tests.settings.wagtail
commands = pytest tests/core tests/integration/wagtail {posargs}

[testenv:py312-dj52-wagtail70]
extras = {[wagtail]extras}
setenv = {[wagtail]setenv}
commands = {[wagtail]commands}
deps =
    Django>=5.2,<5.3
    wagtail>=7.0,<7.1

[testenv:py312-dj60-wagtail73]
extras = {[wagtail]extras}
setenv = {[wagtail]setenv}
commands = {[wagtail]commands}
deps =
    Django>=6.0,<6.1
    wagtail>=7.3,<7.4

[testenv:py314-dj60-wagtail80]
extras = {[wagtail]extras}
setenv = {[wagtail]setenv}
commands = {[wagtail]commands}
deps =
    Django>=6.0,<6.1
    wagtail>=8.0,<8.1
```

- [ ] **Step 3: Create `.github/workflows/tests.yml`**

```yaml
name: Tests

on:
  push:
    branches: [main, "release/**"]
  pull_request:

jobs:
  tox:
    name: ${{ matrix.toxenv }}
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        include:
          - python: "3.12"
            toxenv: py312-dj52
          - python: "3.13"
            toxenv: py313-dj60
          - python: "3.14"
            toxenv: py314-dj61
          - python: "3.12"
            toxenv: py312-dj52-wagtail70
          - python: "3.12"
            toxenv: py312-dj60-wagtail73
          - python: "3.14"
            toxenv: py314-dj60-wagtail80
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}
      - run: python -m pip install tox
      - run: tox -e ${{ matrix.toxenv }}
```

- [ ] **Step 4: Rewrite `Makefile`**

Recipe lines are indented with a tab.

```make
# Use the project virtualenv so every target works with or without
# `source .venv/bin/activate`.
PYTHON = .venv/bin/python
PYTEST = $(PYTHON) -m pytest
MANAGE = $(PYTHON) manage.py
# Interpreter used to create .venv. Must be Python 3.12 or later.
BOOTSTRAP_PYTHON ?= python3.12

.DEFAULT_GOAL := help

# ── Help ──────────────────────────────────────────────────────────────────────

.PHONY: help
help:  ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  %-20s %s\n", $$1, $$2}'

# ── Setup ─────────────────────────────────────────────────────────────────────

.PHONY: install
install:  ## Create .venv (if missing) and install all dev dependencies
	test -d .venv || $(BOOTSTRAP_PYTHON) -m venv .venv
	$(PYTHON) -m pip install -e ".[dev]" -q

# ── Tests ─────────────────────────────────────────────────────────────────────

.PHONY: test-core
test-core:  ## Run core unit tests (tests/core/)
	$(PYTEST) tests/core/ -q

.PHONY: test-wagtail
test-wagtail:  ## Run Wagtail integration tests (tests/integration/wagtail/)
	DJANGO_SETTINGS_MODULE=tests.settings.wagtail $(PYTEST) tests/integration/wagtail/ -q

.PHONY: test
test: test-core test-wagtail  ## Run the core and Wagtail suites in the dev virtualenv

.PHONY: test-matrix
test-matrix:  ## Run every supported Python/Django/Wagtail combination through tox
	$(PYTHON) -m tox

# ── Sandbox databases ─────────────────────────────────────────────────────────

.PHONY: migrate
migrate:  ## Apply migrations to the plain and Wagtail sandbox databases
	$(MANAGE) migrate --settings=sandbox.plain.settings
	$(MANAGE) migrate --settings=sandbox.wagtail.settings

.PHONY: seed
seed:  ## Seed demo Site, Calendar, and Events in the plain and Wagtail sandboxes (idempotent)
	$(MANAGE) create_sample_data --settings=sandbox.plain.settings
	$(MANAGE) create_sample_data --settings=sandbox.wagtail.settings

# ── First-time setup ──────────────────────────────────────────────────────────

.PHONY: dev
dev: install migrate seed  ## Full first-time setup: install + migrate + seed

# ── Sandbox servers ───────────────────────────────────────────────────────────

.PHONY: serve
serve:  ## Start the plain sandbox server  →  /cal/demo/monthly/
	$(MANAGE) runserver --settings=sandbox.plain.settings

.PHONY: serve-wagtail
serve-wagtail:  ## Start the Wagtail sandbox server  →  /cal/demo/monthly/ + /wagtail/
	$(MANAGE) runserver --settings=sandbox.wagtail.settings

# ── django CMS (frozen: not maintained, not part of `make test` or CI) ───────

.PHONY: setup-cms
setup-cms:  ## Install the cms extra, then migrate and seed the CMS sandbox
	$(PYTHON) -m pip install -e ".[cms]" -q
	$(MANAGE) migrate --settings=sandbox.djangocms.settings
	$(MANAGE) create_sample_data --settings=sandbox.djangocms.settings

.PHONY: test-cms
test-cms:  ## Run the frozen CMS tests (needs `make setup-cms`)
	DJANGO_SETTINGS_MODULE=tests.settings.cms $(PYTEST) tests/integration/cms/ -q

.PHONY: serve-cms
serve-cms:  ## Start the CMS sandbox server  →  /fr/cal/demo/monthly/
	$(MANAGE) runserver --settings=sandbox.djangocms.settings
```

- [ ] **Step 5: Ignore tox's directory**

In `.gitignore`, add a line `.tox/` after the line `venv/`. tox writes its environments there, and hatchling packs every file git does not ignore into the sdist.

- [ ] **Step 6: Replace the Python 3.11 virtualenv**

The existing `.venv` was created with Python 3.11 and cannot install a package that requires 3.12.

Run: `.venv/bin/python --version`

If it prints 3.12 or later, skip to the install command. Otherwise **stop and ask the owner to confirm** that the git-ignored directory `.venv` may be deleted and recreated. After they confirm:

Run: `rm -rf .venv`

Run: `python3.12 -m venv .venv`

Run: `.venv/bin/python -m pip install -e ".[dev]"`
Expected: ends with `Successfully installed ...` and lists `django-htmx-calendar`.

- [ ] **Step 7: Run the quick suites**

Run: `make test`
Expected: both suites pass, 0 failed.

- [ ] **Step 8: Run the matrix**

Run: `make test-matrix`
Expected: six environments, each ending `OK`, and a final `congratulations :)`.

If an environment fails:
- with a test that fails only under `tests.settings.wagtail`, add the setting Wagtail needs to `tests/settings/wagtail.py` and rerun that environment with `.venv/bin/python -m tox -e <name>`;
- with an error raised inside django-recurrence, Wagtail or another dependency, stop and report it to the owner with the output (Global Constraints, "declared means tested").

- [ ] **Step 9: Commit**

```bash
git add pyproject.toml tox.ini Makefile .gitignore .github/workflows/tests.yml tests/settings
git commit -m "build: declare the supported range and test it in six tox environments"
```

---

### Task 3: Conversion check, then remove django-cotton

**Files:**
- Modify: `tests/settings/base.py`, `tests/conftest.py`, `tests/core/test_views.py`, `pyproject.toml`, `htmx_calendar/views.py`, every template under `htmx_calendar/templates/`
- Create: `tests/core/test_rendering.py`, `htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html`
- Create then delete: `tests/core/test_conversion_renders.py`, `tests/core/golden/`
- Move: `htmx_calendar/templates/components/*.html` to `htmx_calendar/templates/htmx_calendar/components/`
- Delete: `calendar_page.html`, `day_events.html`

**Interfaces:**
- Consumes: `tests/base.html`; fixtures `calendar`, `event_factory`, `staff_user` from `tests/conftest.py`.
- Produces: fixture `populated_calendar` (the `calendar` fixture plus five events in March 2026: "Alpha" 10th 09:00, "Beta" 10th 11:00 with `show_time`, "Gamma" 10th 14:00, "Closed" 12th 09:00 as an unavailability, "Weekly" every Tuesday from the 3rd at 10:00). Template paths `htmx_calendar/components/<name>.html`. `monthly_day.html` reads the context variable `d` (a day dict with `date`, `is_today`, `is_in_current_month`, `events`) and includes `monthly_day_events.html`, which also reads `d` and `calendar`.

How cotton passes context, which the conversion must reproduce: with default settings, cotton pushes a component's attributes onto the existing context, so a component sees everything its caller sees. `{% include "x.html" with a=b %}` without `only` does the same.

- [ ] **Step 1: Add the shared fixture**

In `tests/conftest.py`, add these imports at the top of the file, next to the existing ones:

```python
from datetime import datetime

from recurrence import WEEKLY
from recurrence import Recurrence
from recurrence import Rule

from htmx_calendar.models import EventInCalendar
```

and this fixture at the end of the file:

```python
@pytest.fixture
def populated_calendar(calendar, event_factory):
    """The test calendar with a busy day, a timed event, an unavailability
    and a weekly series, all in March 2026."""
    tz = timezone.get_current_timezone()

    def add(day, hour, **kwargs):
        start = timezone.make_aware(datetime(2026, 3, day, hour, 0), tz)  # noqa: DTZ001
        event = event_factory(site=calendar.site, dtstart=start, **kwargs)
        EventInCalendar.objects.create(
            event=event,
            calendar=calendar,
            status=EventInCalendar.Status.PUBLISHED,
        )

    add(10, 9, title="Alpha")
    add(10, 11, title="Beta", show_time=True)
    add(10, 14, title="Gamma")
    add(12, 9, title="Closed", unavailability=True)
    add(3, 10, title="Weekly", recurrences=Recurrence(rrules=[Rule(WEEKLY)]))
    return calendar
```

- [ ] **Step 2: Load cotton in the test settings, temporarily**

Append to `tests/settings/base.py`:

```python
# TEMPORARY, for the conversion check only (plan Task 3). Loads django-cotton
# the way a 0.3.1 host does. Removed again in the same task.
INSTALLED_APPS = [*INSTALLED_APPS, "django_cotton.apps.SimpleAppConfig"]
TEMPLATES[0]["APP_DIRS"] = False
TEMPLATES[0]["OPTIONS"]["loaders"] = [
    (
        "django.template.loaders.cached.Loader",
        [
            "django_cotton.cotton_loader.Loader",
            "django.template.loaders.filesystem.Loader",
            "django.template.loaders.app_directories.Loader",
        ],
    ),
]
TEMPLATES[0]["OPTIONS"]["builtins"] = ["django_cotton.templatetags.cotton"]
COTTON_DIR = "components"
```

Run: `.venv/bin/python -c "import django_cotton; print('cotton ok')"`
Expected: `cotton ok`

- [ ] **Step 3: Check the existing suite passes with components really rendering**

Until now `<c-…>` tags passed through as text. This is the first run in which the components render.

Run: `make test-core`
Expected: all pass. If a test fails here, a 0.3.1 template is broken under cotton: stop and report it.

- [ ] **Step 4: Write the conversion test**

Create `tests/core/test_conversion_renders.py`:

```python
"""Temporary. Proves that replacing cotton components with includes changes
no markup. Deleted at the end of plan Task 3, with tests/core/golden/."""

import os
import re
from http import HTTPStatus
from pathlib import Path

import pytest
from django.urls import reverse

GOLDEN_DIR = Path(__file__).parent / "golden"
WRITE = os.environ.get("CAL_WRITE_GOLDEN") == "1"

# March 2026 is in the past, so no cell is "today" and renders are stable.
# The yearly view marks today, so it renders a year that is over.
VIEWS = {
    "monthly": {"year": 2026, "month": 3},
    "weekly": {"year": 2026, "week": 11},
    "daily": {"year": 2026, "month": 3, "day": 10},
    "yearly": {"year": 2025},
}


def normalise(html):
    """Collapse whitespace, drop it between tags, and mask event ids."""
    html = re.sub(r"\s+", " ", html)
    html = re.sub(r">\s+<", "><", html)
    html = re.sub(r"/event/\d+/", "/event/N/", html)
    return html.strip()


@pytest.mark.django_db
@pytest.mark.parametrize("mode", sorted(VIEWS))
@pytest.mark.parametrize("fragment", [False, True], ids=["page", "fragment"])
@pytest.mark.parametrize("as_staff", [False, True], ids=["anonymous", "staff"])
def test_render_matches_saved_render(  # noqa: PLR0913
    client,
    populated_calendar,
    staff_user,
    mode,
    fragment,
    as_staff,
):
    if as_staff:
        client.force_login(staff_user)
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": populated_calendar.slug, **VIEWS[mode]},
    )
    headers = {"HTTP_HX_REQUEST": "true"} if fragment else {}

    resp = client.get(url, **headers)

    assert resp.status_code == HTTPStatus.OK
    body = normalise(resp.content.decode())
    shape = "fragment" if fragment else "page"
    who = "staff" if as_staff else "anonymous"
    path = GOLDEN_DIR / f"{mode}-{shape}-{who}.html"
    if WRITE:
        GOLDEN_DIR.mkdir(exist_ok=True)
        path.write_text(body)
        return
    assert body == normalise(path.read_text())
```

- [ ] **Step 5: Save the sixteen renders, through cotton**

Run: `CAL_WRITE_GOLDEN=1 .venv/bin/python -m pytest tests/core/test_conversion_renders.py -q`
Expected: 16 passed.

Run: `ls tests/core/golden`
Expected: 16 files, named `<mode>-<page|fragment>-<anonymous|staff>.html`.

- [ ] **Step 6: Check the saved renders are real**

Run: `grep -l "<c-" tests/core/golden/monthly-page-anonymous.html tests/core/golden/weekly-fragment-staff.html tests/core/golden/daily-page-staff.html tests/core/golden/yearly-fragment-anonymous.html`
Expected: no output (cotton rendered every component).

Run: `grep -c "Alpha" tests/core/golden/monthly-fragment-anonymous.html`
Expected: `1` or more.

Run: `grep -c "Add event" tests/core/golden/monthly-fragment-staff.html`
Expected: `1` or more.

Run: `grep -c "Add event" tests/core/golden/monthly-fragment-anonymous.html`
Expected: `0`.

- [ ] **Step 7: Run in compare mode and commit the baseline**

Run: `.venv/bin/python -m pytest tests/core/test_conversion_renders.py -q`
Expected: 16 passed.

```bash
git add tests/conftest.py tests/settings/base.py tests/core/test_conversion_renders.py tests/core/golden
git commit -m "test: record the cotton renders for the conversion check"
```

- [ ] **Step 8: Move the components and delete the two dead ones**

Run: `git mv htmx_calendar/templates/components htmx_calendar/templates/htmx_calendar/components`

Run: `git rm htmx_calendar/templates/htmx_calendar/components/calendar_page.html htmx_calendar/templates/htmx_calendar/components/day_events.html`

- [ ] **Step 9: Replace the sixteen self-closing component calls**

All paths below are under `htmx_calendar/templates/htmx_calendar/`. Replace each old string with the new one, keeping the indentation of the line.

| File | Old | New |
|---|---|---|
| `monthly_calendar.html` | `<c-monthly-grid />` | `{% include "htmx_calendar/components/monthly_grid.html" %}` |
| `weekly_calendar.html` | `<c-weekly-grid />` | `{% include "htmx_calendar/components/weekly_grid.html" %}` |
| `daily_calendar.html` | `<c-daily-grid />` | `{% include "htmx_calendar/components/daily_grid.html" %}` |
| `yearly_calendar.html` | `<c-yearly-grid />` | `{% include "htmx_calendar/components/yearly_grid.html" %}` |
| `components/monthly_grid.html` | `<c-header-section mode=view_mode />` | `{% include "htmx_calendar/components/header_section.html" with mode=view_mode %}` |
| `components/weekly_grid.html` | `<c-header-section mode=view_mode />` | `{% include "htmx_calendar/components/header_section.html" with mode=view_mode %}` |
| `components/daily_grid.html` | `<c-header-section mode=view_mode />` | `{% include "htmx_calendar/components/header_section.html" with mode=view_mode %}` |
| `components/yearly_grid.html` | `<c-header-section mode=view_mode />` | `{% include "htmx_calendar/components/header_section.html" with mode=view_mode %}` |
| `components/header_section.html` | `<c-calendar-label mode=view_mode />` | `{% include "htmx_calendar/components/calendar_label.html" with mode=view_mode %}` |
| `components/header_section.html` | `<c-prev mode=view_mode />` | `{% include "htmx_calendar/components/prev.html" with mode=view_mode %}` |
| `components/header_section.html` | `<c-today mode=view_mode />` | `{% include "htmx_calendar/components/today.html" with mode=view_mode %}` |
| `components/header_section.html` | `<c-next mode=view_mode />` | `{% include "htmx_calendar/components/next.html" with mode=view_mode %}` |
| `components/header_section.html` | `<c-mode-toggle mode=view_mode />` | `{% include "htmx_calendar/components/mode_toggle.html" with mode=view_mode %}` |
| `components/weekly_grid.html` | `<c-weekly-table-header />` | `{% include "htmx_calendar/components/weekly_table_header.html" %}` |
| `components/monthly_grid.html` | `<c-monthly-table-header />` | `{% include "htmx_calendar/components/monthly_table_header.html" %}` |
| `components/yearly_grid.html` | `<c-yearly-month />` | `{% include "htmx_calendar/components/yearly_month.html" %}` |

- [ ] **Step 10: Convert the one slot**

`components/monthly_grid.html` wraps each day's event list in `<c-monthly-day …> … </c-monthly-day>`. The wrapped content becomes its own template.

Create `htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html`. Its body is the content that sits between `<c-monthly-day …>` and `</c-monthly-day>` in `monthly_grid.html`, moved verbatim (cut it from there; do not retype the class attributes). With the context comment on top, the file reads:

```django
{# Context: d (one day of the monthly grid), calendar #}
<ol class="mt-2 hidden lg:block">
  {% for e in d.events|slice:":2" %}
    <li>
      <a href="#"
         hx-get="{% url 'htmx_calendar:event_detail' calendar_slug=calendar.slug event_pk=e.event.pk %}?start={{ e.start|date:'c'|urlencode }}"
         hx-target="#dialog"
         hx-swap="innerHTML"
         onclick="window.dispatchEvent(new CustomEvent('open-modal'))"
         class="group flex">
        <p class="flex-auto truncate font-medium {% if e.event.unavailability %}text-red-700 group-hover:text-red-500{% else %}text-gray-900 group-hover:text-accent{% endif %}">
          {{ e.title }}
        </p>
        {% if e.event.show_time %}
          <time datetime="{{ e.start|date:'c' }}"
                class="ml-3 hidden flex-none {% if e.event.unavailability %}text-red-400 group-hover:text-red-500{% else %}text-gray-500 group-hover:text-accent{% endif %} xl:block">
            {{ e.start|date:"H:i" }}
          </time>
        {% endif %}
      </a>
    </li>
  {% endfor %}
</ol>
{% if d.events|length > 2 %}
  <p class="mt-2 text-xs text-gray-500  hidden lg:block">+{{ d.events|length|add:"-2" }} more</p>
{% endif %}
```

In `components/monthly_grid.html`, the loop that held the component becomes:

```django
        {% for d in days %}
          {% include "htmx_calendar/components/monthly_day.html" %}
        {% endfor %}
```

Leave the `{% comment %} … {% endcomment %}` block at the end of `monthly_grid.html` exactly as it is; Task 6 removes it.

In `components/monthly_day.html`, apply these substitutions (do not retype the class attributes):

- `{% if is_in_current_month %}` becomes `{% if d.is_in_current_month %}` (2 occurrences)
- `{% if is_today %}` becomes `{% if d.is_today %}` (2 occurrences)
- `datetime="{{ date }}"` becomes `datetime="{{ d.date|date:'Y-m-d' }}"` (2 occurrences)
- `{{ day }}` becomes `{{ d.date|date:'j' }}` (2 occurrences)
- `{{ slot }}` becomes `{% include "htmx_calendar/components/monthly_day_events.html" %}` (1 occurrence)

and add as its first line:

```django
{# Context: d (one day of the monthly grid), calendar #}
```

- [ ] **Step 11: Update the three references to the old paths**

In `htmx_calendar/views.py`, in `get_template_for_mode`:

```python
        return f"htmx_calendar/components/{mode}_grid.html"
```

In `htmx_calendar/templates/htmx_calendar/cms_monthly_calendar.html`, the last line becomes:

```django
{% include "htmx_calendar/components/monthly_grid.html" %}
```

In `tests/core/test_views.py`, four assertions name a fragment template: `"components/daily_grid.html"`, `"components/monthly_grid.html"`, `"components/weekly_grid.html"` and `"components/yearly_grid.html"`. In each, the string gains the prefix `htmx_calendar/`. For example:

```python
    assert any(t.name == "htmx_calendar/components/daily_grid.html" for t in resp.templates)
```

Run: `grep -n '"components/' tests/core/test_views.py htmx_calendar/views.py`
Expected: no output.

- [ ] **Step 12: Check no cotton syntax is left**

Run: `grep -rn -e "<c-" -e "</c-" -e "{{ slot" htmx_calendar/templates`
Expected: no output.

Run: `git ls-files htmx_calendar/templates/components`
Expected: no output.

- [ ] **Step 13: Compare against the saved renders**

Cotton is still configured, which is fine: no template uses it any more.

Run: `.venv/bin/python -m pytest tests/core/test_conversion_renders.py -q`
Expected: 16 passed.

If a render differs, read the assertion diff:
- a wrong variable, path or attribute in a converted template: fix the template and rerun;
- whitespace only, in a position `normalise` does not cover: extend `normalise` to cover it and say so in the commit message of Step 14;
- anything else you cannot make equal: stop and report it with the diff.

Run: `make test-core`
Expected: all pass.

- [ ] **Step 14: Commit the conversion**

```bash
git add -A htmx_calendar tests
git commit -m "refactor: replace cotton components with includes under htmx_calendar/components"
```

- [ ] **Step 15: Remove cotton**

In `tests/settings/base.py`, delete the whole block added in Step 2 (from the `# TEMPORARY` comment to `COTTON_DIR = "components"`).

In `pyproject.toml`, delete the line `    "django-cotton>=2.6",`.

Run: `.venv/bin/python -m pip uninstall -y django-cotton`

Run: `.venv/bin/python -m pytest tests/core/test_conversion_renders.py -q`
Expected: 16 passed. This is the proof that the renders do not depend on cotton.

Run: `grep -rni "cotton" htmx_calendar pyproject.toml tox.ini tests/settings tests/conftest.py`
Expected: no output.

```bash
git add pyproject.toml tests/settings/base.py
git commit -m "build: drop django-cotton"
```

- [ ] **Step 16: Write the render tests that stay**

Create `tests/core/test_rendering.py`:

```python
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

from tests.core.helpers import linked_event

VIEWS = {
    "monthly": {"year": 2026, "month": 3},
    "weekly": {"year": 2026, "week": 11},
    "daily": {"year": 2026, "month": 3, "day": 10},
    "yearly": {"year": 2026},
}
# The yearly view shows day numbers only, so it is checked by a month name.
EXPECTED_TEXT = {
    "monthly": "Alpha",
    "weekly": "Alpha",
    "daily": "Alpha",
    "yearly": "March",
}


def _get(client, calendar, mode, *, fragment):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **VIEWS[mode]},
    )
    headers = {"HTTP_HX_REQUEST": "true"} if fragment else {}
    return client.get(url, **headers)


@pytest.mark.django_db
@pytest.mark.parametrize("mode", sorted(VIEWS))
@pytest.mark.parametrize("fragment", [False, True], ids=["page", "fragment"])
def test_view_renders_its_components(client, populated_calendar, mode, fragment):
    resp = _get(client, populated_calendar, mode, fragment=fragment)

    assert resp.status_code == HTTPStatus.OK
    body = resp.content.decode()
    assert f'id="{populated_calendar.slug}-{mode}-grid"' in body
    assert EXPECTED_TEXT[mode] in body
    assert "<c-" not in body
    assert "{%" not in body
    assert "{{" not in body


@pytest.mark.django_db
@pytest.mark.parametrize("mode", sorted(VIEWS))
def test_page_carries_the_dialog_and_the_stylesheet(client, populated_calendar, mode):
    body = _get(client, populated_calendar, mode, fragment=False).content.decode()

    assert 'id="cal-dialog"' in body
    assert "htmx_calendar/htmx_calendar.css" in body


@pytest.mark.django_db
def test_event_title_is_escaped_in_the_monthly_grid(client, calendar, event_factory):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(2026, 3, 10, 9, 0), tz)  # noqa: DTZ001
    linked_event(event_factory, calendar, title="<b>Tom & Jerry</b>", dtstart=start)

    body = _get(client, calendar, "monthly", fragment=True).content.decode()

    assert "&lt;b&gt;Tom &amp; Jerry&lt;/b&gt;" in body
    assert "<b>Tom" not in body
```

Run: `.venv/bin/python -m pytest tests/core/test_rendering.py -q`
Expected: 13 passed.

- [ ] **Step 17: Delete the temporary check and commit**

Run: `git rm -r tests/core/golden tests/core/test_conversion_renders.py`

Run: `make test`
Expected: both suites pass.

```bash
git add tests/core/test_rendering.py
git commit -m "test: render every view and component; drop the conversion check"
```

---

### Task 4: Remove django-crispy-forms

**Files:**
- Modify: `htmx_calendar/forms.py`, `htmx_calendar/templates/htmx_calendar/modal_form.html`, `htmx_calendar/static/htmx_calendar/htmx_calendar.css`, `pyproject.toml`, `tests/settings/base.py`
- Create: `htmx_calendar/templates/htmx_calendar/components/event_form_fields.html`, `htmx_calendar/templates/htmx_calendar/components/form_field.html`, `htmx_calendar/templates/htmx_calendar/components/duration_field.html`, `tests/core/test_event_form_rendering.py`

**Interfaces:**
- Consumes: `tests/core/helpers.py` (`one_off_data`, `png_upload`, `linked_event`, `event_url`); views `htmx_calendar:add_event` and `htmx_calendar:edit_event`, which render `htmx_calendar/modal_form.html` with `form`, `calendar` and `can_edit`.
- Produces: `AddEventForm` without a `helper` attribute; constructor `AddEventForm(*args, calendar, **kwargs)`, `save(commit=True, status=None)`, `clean_dtstart` and `media` unchanged. Markup hooks `data-cal-field="<field name>"`, `data-cal-field-type="checkbox|radio"`, `data-cal-error`, `data-cal-help`, `data-cal-required`, `data-cal-form-errors`, `data-cal-duration-inputs`. The duration number input has `id="id_duration_value"`.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_event_form_rendering.py`:

```python
from http import HTTPStatus

import pytest
from django.urls import reverse

from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import png_upload

FIELD_NAMES = [
    "unavailability",
    "event_type",
    "title",
    "dtstart",
    "recurrences",
    "duration",
    "location",
    "description",
    "photo",
]
# Every field but the radio group has a <label for>; the radio group has a legend.
LABEL_TARGETS = [
    "id_unavailability",
    "id_title",
    "id_dtstart",
    "id_recurrences",
    "id_duration_value",
    "id_location",
    "id_description",
    "id_photo",
]
JS_HOOKS = [
    "data-cal-event-form",
    "data-cal-hide-if-unavail",
    "data-cal-show-if-recurrent",
    "data-cal-duration",
    "data-cal-duration-val",
    "data-cal-duration-unit",
]


def _add_url(calendar):
    return reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})


@pytest.fixture
def add_form_html(client, calendar, staff_user):
    client.force_login(staff_user)
    resp = client.get(_add_url(calendar))
    assert resp.status_code == HTTPStatus.OK
    return resp.content.decode()


@pytest.mark.django_db
def test_form_renders_every_field_with_a_label(add_form_html):
    for name in FIELD_NAMES:
        assert f'name="{name}"' in add_form_html
        assert f'data-cal-field="{name}"' in add_form_html
    for target in LABEL_TARGETS:
        assert f'for="{target}"' in add_form_html
    assert "<legend>" in add_form_html


@pytest.mark.django_db
def test_form_keeps_the_javascript_hooks(add_form_html):
    for hook in JS_HOOKS:
        assert hook in add_form_html


@pytest.mark.django_db
def test_form_carries_a_csrf_token(add_form_html):
    assert 'name="csrfmiddlewaretoken"' in add_form_html


@pytest.mark.django_db
def test_missing_title_shows_an_error(client, calendar, staff_user):
    client.force_login(staff_user)

    resp = client.post(_add_url(calendar), data=one_off_data(""))

    assert resp.status_code == HTTPStatus.OK
    body = resp.content.decode()
    assert "data-cal-error" in body
    assert "This field is required." in body


@pytest.mark.django_db
def test_invalid_duration_shows_an_error(client, calendar, staff_user):
    client.force_login(staff_user)
    data = {**one_off_data("Workshop"), "duration": "abc"}

    resp = client.post(_add_url(calendar), data=data)

    assert resp.status_code == HTTPStatus.OK
    assert "Enter a whole number." in resp.content.decode()


@pytest.mark.django_db
def test_invalid_submission_keeps_the_submitted_duration(client, calendar, staff_user):
    client.force_login(staff_user)
    data = {**one_off_data(""), "duration": 90}

    body = client.post(_add_url(calendar), data=data).content.decode()

    assert 'name="duration" value="90"' in body
    assert 'data-cal-duration-val value="90"' in body


@pytest.mark.django_db
def test_edit_form_shows_and_keeps_the_current_photo(
    client,
    calendar,
    staff_user,
    event_factory,
    settings,
    tmp_path,
):
    settings.MEDIA_ROOT = str(tmp_path)
    event = linked_event(
        event_factory,
        calendar,
        title="With photo",
        photo=png_upload("keep.png"),
    )
    client.force_login(staff_user)
    url = event_url("edit_event", calendar, event)

    body = client.get(url).content.decode()
    resp = client.post(url, data=one_off_data("With photo"))

    assert "events/keep" in body
    assert resp.status_code == HTTPStatus.NO_CONTENT
    event.refresh_from_db()
    assert event.photo.name.startswith("events/keep")


@pytest.mark.django_db
def test_edit_form_is_read_only_without_edit_permission(
    client,
    calendar,
    regular_user,
    event_factory,
):
    event = linked_event(event_factory, calendar, title="Locked")
    client.force_login(regular_user)

    body = client.get(event_url("edit_event", calendar, event)).content.decode()

    assert "<fieldset disabled>" in body
    assert 'value="Locked"' in body
    assert 'type="submit"' not in body
```

- [ ] **Step 2: Run them and see the new behaviour missing**

Run: `.venv/bin/python -m pytest tests/core/test_event_form_rendering.py -q`
Expected: 4 failed, 4 passed. The failures are `test_form_renders_every_field_with_a_label` (no `data-cal-field`), `test_missing_title_shows_an_error` (no `data-cal-error`), `test_invalid_duration_shows_an_error` and `test_invalid_submission_keeps_the_submitted_duration`. The other four describe behaviour crispy already gave and must keep passing. If `test_form_carries_a_csrf_token` fails here too, note it and carry on: Step 7 adds the token.

- [ ] **Step 3: Make the form a plain `ModelForm`**

In `htmx_calendar/forms.py`:

Delete the four crispy imports. The import block becomes:

```python
from django import forms
from django.forms import Media
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from recurrence import Recurrence
from recurrence.forms import RecurrenceField as RecurrenceFormField

from .models import Calendar
from .models import Event
from .models import EventInCalendar
```

Add one sentence at the end of the class docstring:

```python
    The form is laid out by ``htmx_calendar/components/event_form_fields.html``.
```

Replace the whole `__init__` method (everything from `def __init__` to the line before `def clean_dtstart`) with:

```python
    def __init__(self, *args, calendar: Calendar, **kwargs):
        super().__init__(*args, **kwargs)
        self.calendar = calendar
```

Leave the field declarations, `Meta`, `media`, `clean_dtstart` and `save` as they are.

- [ ] **Step 4: Create the field template**

Create `htmx_calendar/templates/htmx_calendar/components/form_field.html`:

```django
{# Context: field (a bound field of the event form) #}
{% if field.widget_type == "checkbox" %}
  <div data-cal-field="{{ field.name }}" data-cal-field-type="checkbox">
    {{ field }}
    <label for="{{ field.id_for_label }}">{{ field.label }}</label>
    {% if field.help_text %}<p data-cal-help>{{ field.help_text }}</p>{% endif %}
    {% for error in field.errors %}<p data-cal-error>{{ error }}</p>{% endfor %}
  </div>
{% elif field.widget_type == "radioselect" %}
  <fieldset data-cal-field="{{ field.name }}" data-cal-field-type="radio">
    <legend>{{ field.label }}{% if field.field.required %}<span data-cal-required aria-hidden="true">*</span>{% endif %}</legend>
    {{ field }}
    {% if field.help_text %}<p data-cal-help>{{ field.help_text }}</p>{% endif %}
    {% for error in field.errors %}<p data-cal-error>{{ error }}</p>{% endfor %}
  </fieldset>
{% else %}
  <div data-cal-field="{{ field.name }}">
    <label for="{{ field.id_for_label }}">{{ field.label }}{% if field.field.required %}<span data-cal-required aria-hidden="true">*</span>{% endif %}</label>
    {{ field }}
    {% if field.help_text %}<p data-cal-help>{{ field.help_text }}</p>{% endif %}
    {% for error in field.errors %}<p data-cal-error>{{ error }}</p>{% endfor %}
  </div>
{% endif %}
```

- [ ] **Step 5: Create the duration template**

Create `htmx_calendar/templates/htmx_calendar/components/duration_field.html`. The value comes from the bound field, so a submitted value survives a validation error:

```django
{% load i18n %}
{# Context: field (the bound duration field of the event form) #}
<div data-cal-field="{{ field.name }}" data-cal-duration>
  <label for="id_duration_value">{{ field.label }}<span data-cal-required aria-hidden="true">*</span></label>
  <div data-cal-duration-inputs>
    <input type="number" min="1" id="id_duration_value" data-cal-duration-val value="{{ field.value|default_if_none:0 }}">
    <select data-cal-duration-unit aria-label="{% trans 'Unit' %}">
      <option value="1">{% trans "minutes" %}</option>
      <option value="60">{% trans "hours" %}</option>
      <option value="1440">{% trans "days" %}</option>
    </select>
    <input type="hidden" name="duration" value="{{ field.value|default_if_none:0 }}">
  </div>
  {% for error in field.errors %}<p data-cal-error>{{ error }}</p>{% endfor %}
</div>
```

- [ ] **Step 6: Create the layout template**

Create `htmx_calendar/templates/htmx_calendar/components/event_form_fields.html`. The order and the two kinds of wrapper are the ones the crispy layout had:

```django
{# Context: form (AddEventForm) #}
{% if form.non_field_errors %}
  <div data-cal-form-errors role="alert">
    {% for error in form.non_field_errors %}<p data-cal-error>{{ error }}</p>{% endfor %}
  </div>
{% endif %}
{% include "htmx_calendar/components/form_field.html" with field=form.unavailability %}
{% include "htmx_calendar/components/form_field.html" with field=form.event_type %}
<div data-cal-hide-if-unavail>
  {% include "htmx_calendar/components/form_field.html" with field=form.title %}
</div>
{% include "htmx_calendar/components/form_field.html" with field=form.dtstart %}
<div data-cal-show-if-recurrent style="display:none">
  {% include "htmx_calendar/components/form_field.html" with field=form.recurrences %}
</div>
{% include "htmx_calendar/components/duration_field.html" with field=form.duration %}
<div data-cal-hide-if-unavail>
  {% include "htmx_calendar/components/form_field.html" with field=form.location %}
  {% include "htmx_calendar/components/form_field.html" with field=form.description %}
  {% include "htmx_calendar/components/form_field.html" with field=form.photo %}
</div>
```

- [ ] **Step 7: Point the modal at the new templates**

In `htmx_calendar/templates/htmx_calendar/modal_form.html`, make three edits.

The first line becomes:

```django
{% load i18n %}
```

Directly after the opening `<form … data-cal-unavailable-title="…">` tag, add the CSRF token (crispy used to emit it):

```django
  {% csrf_token %}
```

The block that renders the form becomes:

```django
  <div class="px-6 py-4">
    {% if can_edit %}
      {% include "htmx_calendar/components/event_form_fields.html" %}
    {% else %}
      <fieldset disabled>
        {% include "htmx_calendar/components/event_form_fields.html" %}
      </fieldset>
    {% endif %}
  </div>
```

- [ ] **Step 8: Style the form in the package stylesheet**

Append to `htmx_calendar/static/htmx_calendar/htmx_calendar.css`. The child combinators (`>`) matter: they keep these rules off the controls django-recurrence builds inside its own widget.

```css
/* Event form. Plain rules, so the form needs neither a form library nor
   Tailwind. Not in a cascade layer on purpose: they must win over a host's
   CSS reset. */
[data-cal-event-form] {
  --cal-form-text: #111827;
  --cal-form-muted: #6b7280;
  --cal-form-border: #d1d5db;
  --cal-form-focus: #2563eb;
  --cal-form-error: #b91c1c;
  --cal-form-radius: 0.375rem;
}

[data-cal-event-form] [data-cal-field],
[data-cal-event-form] [data-cal-form-errors] {
  min-width: 0;
  margin: 0 0 1rem;
  padding: 0;
  border: 0;
}

[data-cal-event-form] [data-cal-field] > label:first-child,
[data-cal-event-form] [data-cal-field] > legend {
  display: block;
  margin: 0 0 0.25rem;
  padding: 0;
  color: var(--cal-form-text);
  font-size: 0.875rem;
  font-weight: 600;
}

[data-cal-event-form] [data-cal-required] {
  margin-left: 0.125rem;
  color: var(--cal-form-error);
}

[data-cal-event-form] [data-cal-field] > input[type="text"],
[data-cal-event-form] [data-cal-field] > input[type="datetime-local"],
[data-cal-event-form] [data-cal-field] > textarea,
[data-cal-event-form] [data-cal-duration-inputs] > input[type="number"],
[data-cal-event-form] [data-cal-duration-inputs] > select {
  box-sizing: border-box;
  padding: 0.375rem 0.625rem;
  border: 1px solid var(--cal-form-border);
  border-radius: var(--cal-form-radius);
  background: #fff;
  color: var(--cal-form-text);
  font: inherit;
  font-size: 0.875rem;
}

[data-cal-event-form] [data-cal-field] > input[type="text"],
[data-cal-event-form] [data-cal-field] > input[type="datetime-local"],
[data-cal-event-form] [data-cal-field] > textarea {
  display: block;
  width: 100%;
}

[data-cal-event-form] [data-cal-field] > input:focus,
[data-cal-event-form] [data-cal-field] > textarea:focus,
[data-cal-event-form] [data-cal-duration-inputs] > input:focus,
[data-cal-event-form] [data-cal-duration-inputs] > select:focus {
  outline: 2px solid var(--cal-form-focus);
  outline-offset: 1px;
}

[data-cal-event-form] [data-cal-field-type="checkbox"] {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

[data-cal-event-form] [data-cal-field-type="checkbox"] > label {
  color: var(--cal-form-text);
  font-size: 0.875rem;
  font-weight: 600;
}

[data-cal-event-form] [data-cal-field-type="radio"] label {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  margin-right: 1rem;
  color: var(--cal-form-text);
  font-size: 0.875rem;
}

[data-cal-event-form] [data-cal-duration-inputs] {
  display: flex;
  gap: 0.5rem;
}

[data-cal-event-form] [data-cal-duration-inputs] > input[type="number"] {
  width: 6rem;
}

[data-cal-event-form] [data-cal-help] {
  flex-basis: 100%;
  margin: 0.25rem 0 0;
  color: var(--cal-form-muted);
  font-size: 0.75rem;
}

[data-cal-event-form] [data-cal-error] {
  flex-basis: 100%;
  margin: 0.25rem 0 0;
  color: var(--cal-form-error);
  font-size: 0.75rem;
}
```

- [ ] **Step 9: Run the form tests**

Run: `.venv/bin/python -m pytest tests/core/test_event_form_rendering.py -q`
Expected: 8 passed.

Run: `make test-core`
Expected: all pass.

- [ ] **Step 10: Remove crispy from the dependencies and the test settings**

In `pyproject.toml`, delete the line `    "django-crispy-forms>=2.0",` from `dependencies` and the line `    "crispy-bootstrap5",` from the `test` extra.

In `tests/settings/base.py`, delete from `INSTALLED_APPS` the two lines:

```python
    "crispy_forms",
    "crispy_bootstrap5",
```

and delete the two settings:

```python
CRISPY_TEMPLATE_PACK = "bootstrap5"
CRISPY_ALLOWED_TEMPLATE_PACKS = ("uni_form", "bootstrap3", "bootstrap4", "bootstrap5")
```

Run: `.venv/bin/python -m pip uninstall -y django-crispy-forms crispy-bootstrap5`

Run: `grep -rn "crispy" htmx_calendar pyproject.toml tox.ini tests/core tests/conftest.py tests/settings/base.py tests/settings/wagtail.py sandbox/plain sandbox/wagtail`
Expected: no output.

- [ ] **Step 11: Run everything on the whole range**

Run: `make test`
Expected: both suites pass.

Run: `make test-matrix`
Expected: six environments `OK`. A failure caused by a dependency is handled as in Task 2 Step 8.

- [ ] **Step 12: Commit**

```bash
git add -A htmx_calendar tests pyproject.toml
git commit -m "refactor: render the event form with package templates; drop django-crispy-forms"
```

---

### Task 5: French strings, and names that follow the request's language

**Files:**
- Modify: `htmx_calendar/calendar_utils.py`, `htmx_calendar/services.py`, `htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html`, `htmx_calendar/locale/fr/LC_MESSAGES/django.po`, `htmx_calendar/locale/fr/LC_MESSAGES/django.mo`
- Create: `tests/core/test_i18n.py`

**Interfaces:**
- Consumes: `tests/core/helpers.linked_event`; `get_monthly_context(calendar, year, month)` from `htmx_calendar/services.py`; `monthly_day_events.html` from Task 3; the string "Unit" added by Task 4's duration template.
- Produces: `calendar_utils.weekday_names(*, abbreviated: bool) -> list[str]` (Monday first) and `calendar_utils.month_names(*, abbreviated: bool) -> list[str]` (January first), both in the active language. The module constants `WEEKDAYS_ABBR`, `WEEKDAYS`, `MONTHS_ABBR`, `MONTHS` and the functions `_get_weekdays`, `_get_months` no longer exist. The context key `WEEKDAYS_ABBR` keeps its name.

- [ ] **Step 1: Check the gettext tools are installed**

Run: `which xgettext msgfmt`
Expected: two paths. If either is missing, stop and ask the owner (on macOS: `brew install gettext`).

- [ ] **Step 2: Write the tests**

Create `tests/core/test_i18n.py`:

```python
from datetime import datetime

import pytest
from django.urls import reverse
from django.utils import timezone
from django.utils import translation

from htmx_calendar.calendar_utils import month_names
from htmx_calendar.models import EventInCalendar
from htmx_calendar.services import get_monthly_context
from tests.core.helpers import linked_event


def _fragment(client, calendar, mode, **kwargs):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **kwargs},
    )
    return client.get(url, HTTP_HX_REQUEST="true").content.decode()


def _monthly_fragment(client, calendar):
    return _fragment(client, calendar, "monthly", year=2026, month=3)


def _weekly_fragment(client, calendar):
    return _fragment(client, calendar, "weekly", year=2026, week=11)


def _events_on_10_march(event_factory, calendar, count):
    tz = timezone.get_current_timezone()
    for index in range(count):
        start = timezone.make_aware(datetime(2026, 3, 10, 9 + index, 0), tz)  # noqa: DTZ001
        linked_event(event_factory, calendar, title=f"Event {index}", dtstart=start)


@pytest.mark.django_db
def test_weekday_names_follow_the_active_language(calendar):
    with translation.override("en"):
        english = get_monthly_context(calendar, year=2026, month=3)["WEEKDAYS_ABBR"]
    with translation.override("fr"):
        french = get_monthly_context(calendar, year=2026, month=3)["WEEKDAYS_ABBR"]

    assert english[0] == "Mon"
    assert len(french) == len(english)
    assert french != english


def test_month_names_follow_the_active_language():
    with translation.override("en"):
        assert month_names(abbreviated=False)[0] == "January"
    with translation.override("fr"):
        assert month_names(abbreviated=False)[0] == "janvier"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("count", "expected"),
    [(3, "+1 more</p>"), (4, "+2 more</p>")],
)
def test_overflow_line_counts_the_hidden_events(
    client,
    calendar,
    event_factory,
    count,
    expected,
):
    _events_on_10_march(event_factory, calendar, count)

    assert expected in _monthly_fragment(client, calendar)


@pytest.mark.django_db
def test_two_events_show_no_overflow_line(client, calendar, event_factory):
    _events_on_10_march(event_factory, calendar, 2)

    assert "more</p>" not in _monthly_fragment(client, calendar)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("count", "expected"),
    [(3, "+1 autre</p>"), (4, "+2 autres</p>")],
)
def test_overflow_line_is_french_with_plural_forms(  # noqa: PLR0913
    client,
    calendar,
    event_factory,
    settings,
    count,
    expected,
):
    settings.LANGUAGE_CODE = "fr"
    _events_on_10_march(event_factory, calendar, count)

    body = _monthly_fragment(client, calendar)

    assert expected in body
    assert "more" not in body


@pytest.mark.django_db
def test_week_label_is_english_by_default(client, calendar):
    assert "Week 11 2026" in _weekly_fragment(client, calendar)


@pytest.mark.django_db
def test_week_label_is_french(client, calendar, settings):
    settings.LANGUAGE_CODE = "fr"

    body = _weekly_fragment(client, calendar)

    assert "Semaine 11 2026" in body
    assert "Week" not in body


def test_status_labels_are_french():
    with translation.override("fr"):
        assert str(EventInCalendar.Status.PUBLISHED.label) == "Publié"
        assert str(EventInCalendar.Status.REJECTED.label) == "Rejeté"
```

Setting `settings.LANGUAGE_CODE` through the fixture makes French the language of the whole request, because the test settings have no `LocaleMiddleware`.

- [ ] **Step 3: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_i18n.py -q`
Expected: collection fails with `ImportError: cannot import name 'month_names'`.

- [ ] **Step 4: Compute the names per call**

In `htmx_calendar/calendar_utils.py`, add to the imports:

```python
from django.utils.translation import gettext as _
```

Delete the functions `_get_weekdays` and `_get_months` and the four constants `WEEKDAYS_ABBR`, `WEEKDAYS`, `MONTHS_ABBR`, `MONTHS`. Keep `MAX_ISO_WEEKS`, `HOURS_PER_DAY` and `MINUTES_PER_DAY`. In their place:

```python
MAX_ISO_WEEKS = 53
HOURS_PER_DAY = 24
MINUTES_PER_DAY = 1440


def weekday_names(*, abbreviated):
    """Return the day names, Monday first, in the active language.

    Call this per request. Computed at import, the names would be frozen in
    whatever language was active when the module loaded.
    """
    monday = date(2024, 1, 1)
    fmt = "D" if abbreviated else "l"
    return [date_format(monday + timedelta(days=i), fmt) for i in range(7)]


def month_names(*, abbreviated):
    """Return the month names, January first, in the active language."""
    fmt = "b" if abbreviated else "F"
    return [date_format(date(2024, month, 1), fmt) for month in range(1, 13)]
```

In the same file, in `build_weekly_grid`, the line `label = f"Week {week} {year}"` becomes:

```python
    label = _("Week %(week)s %(year)s") % {"week": week, "year": year}
```

In `htmx_calendar/services.py`, the import `from .calendar_utils import WEEKDAYS_ABBR` becomes:

```python
from .calendar_utils import weekday_names
```

and each of the four context entries `"WEEKDAYS_ABBR": WEEKDAYS_ABBR,` (one per `get_*_context` function) becomes:

```python
        "WEEKDAYS_ABBR": weekday_names(abbreviated=True),
```

Run: `grep -rn -e "_get_weekdays" -e "_get_months" -e "MONTHS" -e "WEEKDAYS" htmx_calendar tests --include=*.py`
Expected: only the four `"WEEKDAYS_ABBR": weekday_names(abbreviated=True),` lines in `services.py`.

- [ ] **Step 5: Mark the overflow line for translation**

In `htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html`, add as the first line:

```django
{% load i18n %}
```

and replace the last three lines (the `{% if d.events|length > 2 %}` block) with:

```django
{% if d.events|length > 2 %}
  {% with extra=d.events|length|add:"-2" %}
    <p class="mt-2 text-xs text-gray-500 hidden lg:block">{% blocktranslate count counter=extra %}+{{ counter }} more{% plural %}+{{ counter }} more{% endblocktranslate %}</p>
  {% endwith %}
{% endif %}
```

- [ ] **Step 6: Regenerate the French catalogue**

Run, with `htmx_calendar/` as the working directory: `../.venv/bin/django-admin makemessages -l fr`
Expected: `processing locale fr`.

Then, in `htmx_calendar/locale/fr/LC_MESSAGES/django.po`, set these translations:

```po
#, python-format
msgid "Week %(week)s %(year)s"
msgstr "Semaine %(week)s %(year)s"

#, python-format
msgid "+%(counter)s more"
msgid_plural "+%(counter)s more"
msgstr[0] "+%(counter)s autre"
msgstr[1] "+%(counter)s autres"

msgid "Published"
msgstr "Publié"

msgid "Rejected"
msgstr "Rejeté"

msgid "Unit"
msgstr "Unité"
```

`makemessages` may guess a translation for a new string and mark it `#, fuzzy`. Remove every `#, fuzzy` line and make sure the five entries above read exactly as shown. The entries for "minutes", "hours", "days" and "Duration" must still carry their French text ("minutes", "heures", "jours", "Durée").

Run: `grep -c "fuzzy" htmx_calendar/locale/fr/LC_MESSAGES/django.po`
Expected: `0`

- [ ] **Step 7: Compile the catalogue**

Run, with `htmx_calendar/` as the working directory: `../.venv/bin/django-admin compilemessages -l fr`
Expected: `processing file django.po in …/locale/fr/LC_MESSAGES`.

- [ ] **Step 8: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_i18n.py -q`
Expected: 10 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 9: Commit**

```bash
git add -A htmx_calendar tests/core/test_i18n.py
git commit -m "i18n: translate the overflow and week labels; compute day and month names per request"
```

---

### Task 6: Markup fixes and the dialog position

**Files:**
- Modify: `htmx_calendar/templates/htmx_calendar/components/daily_grid.html`, `htmx_calendar/templates/htmx_calendar/components/monthly_grid.html`, `htmx_calendar/static/htmx_calendar/htmx_calendar.css`, `tests/core/test_rendering.py`, `tests/core/test_views.py`

**Interfaces:**
- Consumes: `_get(client, calendar, mode, *, fragment)` and `populated_calendar` in `tests/core/test_rendering.py`; `linked_event`, `event_url`, `png_upload` from `tests/core/helpers.py`.
- Produces: nothing later tasks depend on.

- [ ] **Step 1: Write the failing test for the placeholder panel**

Append to `tests/core/test_rendering.py`:

```python
@pytest.mark.django_db
def test_daily_view_has_no_placeholder_month_panel(client, populated_calendar):
    body = _get(client, populated_calendar, "daily", fragment=True).content.decode()

    assert "January 2022" not in body
    assert "2022-" not in body
```

Run: `.venv/bin/python -m pytest tests/core/test_rendering.py -q -k placeholder`
Expected: 1 failed (`"January 2022"` is in the body).

- [ ] **Step 2: Remove the placeholder panel from the daily grid**

From the `md` breakpoint up, `daily_grid.html` shows a hard-coded month panel. It starts at the line containing `class="hidden w-1/2 max-w-md flex-none border-l border-gray-100 px-8 py-10 md:block"` and its closing `</div>` is the third line from the end of the file. Delete it with:

```bash
.venv/bin/python - <<'PY'
from pathlib import Path

path = Path("htmx_calendar/templates/htmx_calendar/components/daily_grid.html")
lines = path.read_text().splitlines(keepends=True)
marker = 'class="hidden w-1/2 max-w-md flex-none border-l border-gray-100 px-8 py-10 md:block"'
start = next(i for i, line in enumerate(lines) if marker in line)
# The panel's own closing tag is the third line from the end of the file.
assert [line.strip() for line in lines[-3:]] == ["</div>", "</div>", "</div>"]
del lines[start : len(lines) - 2]
path.write_text("".join(lines))
print(f"kept {len(lines)} lines")
PY
```

Expected: `kept 85 lines`

Run: `tail -n 7 htmx_calendar/templates/htmx_calendar/components/daily_grid.html`
Expected:

```
            </ol>
          </div>
        </div>
      </div>
    </div>
  </div>
</div>
```

Run: `.venv/bin/python -m pytest tests/core/test_rendering.py -q`
Expected: 14 passed.

- [ ] **Step 3: Remove the commented-out block from the monthly grid**

In `htmx_calendar/templates/htmx_calendar/components/monthly_grid.html`, delete everything from the line that starts `{% comment %} <div id="day-events"` through the line that ends `</div> {% endcomment %}`. The file then ends:

```django
      </div>
    </div>
  </div>
</div>
```

Run: `grep -c "comment" htmx_calendar/templates/htmx_calendar/components/monthly_grid.html`
Expected: `0`

- [ ] **Step 4: Reproduce the dialog in the corner**

Create a throwaway page outside the repository. Do not commit it.

Run: `mktemp -d`
Call the directory it prints `TMP`.

Run: `pwd`
Call the repository path it prints `REPO`.

Write `TMP/dialog-check.html`, with `REPO` replaced by the real path:

```html
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
<link rel="stylesheet" href="file://REPO/htmx_calendar/static/htmx_calendar/htmx_calendar.css">
</head>
<body>
<dialog id="cal-dialog"><div id="dialog" style="height: 200px">Dialog</div></dialog>
<pre id="result">PENDING</pre>
<script>
window.addEventListener("load", function () {
  setTimeout(function () {
    var dialog = document.getElementById("cal-dialog");
    dialog.showModal();
    var box = dialog.getBoundingClientRect();
    var dx = Math.abs((box.left + box.right) / 2 - window.innerWidth / 2);
    var dy = Math.abs((box.top + box.bottom) / 2 - window.innerHeight / 2);
    document.getElementById("result").textContent =
      (dx < 2 && dy < 2 ? "CENTRED" : "NOT CENTRED") + " dx=" + dx + " dy=" + dy;
  }, 1000);
});
</script>
</body>
</html>
```

Run: `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --window-size=1200,800 --virtual-time-budget=8000 --dump-dom "file://TMP/dialog-check.html"`
Expected: the output contains `<pre id="result">NOT CENTRED dx=…` with `dx` well above 2. This reproduces the defect: Tailwind 4 resets the margin browsers give a modal dialog.

If the output shows `PENDING`, the page's script had not run yet: rerun with `--timeout=5000` in place of `--virtual-time-budget=8000`. If Chrome is not installed at that path, ask the owner to open the file in a browser and report the line the page shows. If the result is `CENTRED` before the fix, stop and report it: the premise of the fix is then wrong.

- [ ] **Step 5: Fix the dialog position**

In `htmx_calendar/static/htmx_calendar/htmx_calendar.css`, in the `#cal-dialog` rule, add as its first declaration:

```css
  /* Tailwind 4's reset removes the margin browsers give a modal dialog,
     which leaves it in the top-left corner. Restate the browser default. */
  margin: auto;
```

Run the Chrome command of Step 4 again.
Expected: `<pre id="result">CENTRED dx=…`.

- [ ] **Step 6: Extend the anonymous-visitor test of the event summary**

In `tests/core/test_views.py`, replace `test_event_detail_view_shows_published_event_to_anonymous` with:

```python
@pytest.mark.django_db
def test_event_detail_view_shows_published_event_to_anonymous(
    client,
    calendar,
    event_factory,
    settings,
    tmp_path,
):
    settings.SITE_ID = calendar.site_id
    settings.MEDIA_ROOT = str(tmp_path)
    settings.MEDIA_URL = "/media/"
    event = linked_event(
        event_factory,
        calendar,
        title="Open workshop",
        description="Bring your own tools.",
        photo=png_upload("workshop.png"),
    )

    resp = client.get(event_url("event_detail", calendar, event))

    assert resp.status_code == HTTPStatus.OK
    assert any(t.name == "htmx_calendar/event_detail.html" for t in resp.templates)
    assert resp.context["can_edit"] is False
    body = resp.content.decode()
    assert "Open workshop" in body
    assert "Bring your own tools." in body
    assert event.photo.url in body
```

This test passes without a code change: 0.3.1 already shows both. It pins the behaviour.

- [ ] **Step 7: Run and commit**

Run: `make test`
Expected: both suites pass.

```bash
git add -A htmx_calendar tests
git commit -m "fix: centre the dialog under Tailwind 4; remove placeholder and dead markup"
```

---

### Task 7: Sandboxes that serve the calendar and the form

**Files:**
- Modify: `sandbox/plain/templates/base.html`, `sandbox/wagtail/templates/base.html`, `sandbox/plain/urls.py`, `sandbox/wagtail/urls.py`, `sandbox/README.md`, `Makefile`
- Create: `sandbox/management/commands/check_sandbox.py`

**Interfaces:**
- Consumes: the `demo` calendar created by `create_sample_data`; URL names of `htmx_calendar.urls` mounted at `/cal/`.
- Produces: management command `check_sandbox`; make target `check-sandbox`.

The sandbox base templates have no `extra_head` or `modal` block, so the package's stylesheet, script and dialog never reach the page, and the sandboxes have no `/jsi18n/` route, which the recurrence widget loads. Without those the add-event form cannot work in a browser.

- [ ] **Step 1: Write the check command**

Create `sandbox/management/commands/check_sandbox.py`:

```python
"""Check that this sandbox serves the calendar and a working add-event form."""

from http import HTTPStatus

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.test import Client

from htmx_calendar.models import Event

MONTHLY_URL = "/cal/demo/monthly/"
ADD_URL = "/cal/demo/add-event/"
EVENT_TITLE = "Sandbox check"


class Command(BaseCommand):
    help = "Requests the demo calendar and posts an event, with CSRF checks on."

    def handle(self, *args, **options):
        client = Client(enforce_csrf_checks=True, SERVER_NAME="localhost")

        page = client.get(MONTHLY_URL)
        self._expect(page.status_code == HTTPStatus.OK, "monthly page answers 200")
        body = page.content.decode()
        self._expect('id="demo-monthly-grid"' in body, "monthly grid is rendered")
        self._expect("<c-" not in body, "no unrendered component tags")
        self._expect('id="cal-dialog"' in body, "the dialog is in the page")
        self._expect(
            "htmx_calendar/htmx_calendar.css" in body,
            "the package stylesheet is linked",
        )
        self._expect(
            client.get("/jsi18n/").status_code == HTTPStatus.OK,
            "/jsi18n/ is served",
        )

        user, _ = get_user_model().objects.get_or_create(
            username="sandbox-check",
            defaults={"is_staff": True, "is_active": True},
        )
        client.force_login(user)

        form = client.get(ADD_URL)
        self._expect(form.status_code == HTTPStatus.OK, "add-event form answers 200")
        self._expect(
            "csrfmiddlewaretoken" in form.content.decode(),
            "the form carries a CSRF token",
        )

        data = {
            "event_type": "one_off",
            "title": EVENT_TITLE,
            "dtstart": "2026-03-02T10:00",
            "duration": "60",
        }
        refused = client.post(ADD_URL, data)
        self._expect(
            refused.status_code == HTTPStatus.FORBIDDEN,
            "a post without the token is refused",
        )
        token = client.cookies["csrftoken"].value
        accepted = client.post(ADD_URL, {**data, "csrfmiddlewaretoken": token})
        self._expect(
            accepted.status_code == HTTPStatus.NO_CONTENT,
            "a post with the token creates the event",
        )

        Event.objects.filter(title=EVENT_TITLE).delete()
        self.stdout.write(self.style.SUCCESS("Sandbox OK"))

    def _expect(self, condition, label):
        if not condition:
            msg = f"Sandbox check failed: {label}"
            raise CommandError(msg)
        self.stdout.write(f"  ok: {label}")
```

- [ ] **Step 2: Add the make target**

In `Makefile`, after the `serve-wagtail` target, add (recipe lines indented with a tab):

```make
.PHONY: check-sandbox
check-sandbox:  ## Request the demo calendar and post an event in both sandboxes
	$(MANAGE) check_sandbox --settings=sandbox.plain.settings
	$(MANAGE) check_sandbox --settings=sandbox.wagtail.settings
```

- [ ] **Step 3: Run it and see the sandboxes fail**

Run: `make migrate`
Expected: migrations apply in both sandboxes.

Run: `make seed`
Expected: `Sample data ready.` twice.

Run: `make check-sandbox`
Expected: fails with `Sandbox check failed: the dialog is in the page`.

- [ ] **Step 4: Give the sandbox base templates the two blocks**

In both `sandbox/plain/templates/base.html` and `sandbox/wagtail/templates/base.html`, add directly before `</head>`:

```django
    {% block extra_head %}{% endblock %}
```

and directly after `<body>`:

```django
    {% block modal %}{% endblock %}
```

- [ ] **Step 5: Add the JavaScript catalogue route**

In `sandbox/plain/urls.py`, add the import:

```python
from django.views.i18n import JavaScriptCatalog
```

and, before the `path("cal/", …)` entry:

```python
    path("jsi18n/", JavaScriptCatalog.as_view(), name="javascript-catalog"),
```

Make the same two additions in `sandbox/wagtail/urls.py`. There the new entry must stay above `path("", include(wagtail_urls))`, which matches everything.

- [ ] **Step 6: Run the check**

Run: `make check-sandbox`
Expected: ten `ok:` lines and `Sandbox OK`, for each of the two sandboxes.

- [ ] **Step 7: Update `sandbox/README.md`**

Replace the file's content with:

````markdown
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
````

- [ ] **Step 8: Commit**

```bash
git add -A sandbox Makefile
git commit -m "chore(sandbox): serve the dialog, assets and jsi18n; add check-sandbox"
```

---

### Task 8: Docs, version, and the final checks

**Files:**
- Modify: `README.md`, `CHANGELOG.md`, `ROADMAP.md`, `CLAUDE.md`, `pyproject.toml`, `docs/superpowers/specs/2026-05-23-template-customization-design.md`, `docs/superpowers/specs/2026-05-27-event-rendering-design.md`

**Interfaces:**
- Consumes: everything above.
- Produces: version `0.4.0`; a branch ready for the owner to review.

- [ ] **Step 1: Set the version**

In `pyproject.toml`: `version = "0.4.0"`.

- [ ] **Step 2: Update `README.md`**

The file currently holds the 0.3.1 text. Make these edits.

(a) Directly under the title line `# django-htmx-calendar`, add:

```markdown
> 0.x releases may change templates and settings between minor versions. Read
> [CHANGELOG.md](CHANGELOG.md) before upgrading.
```

(b) In the opening paragraph, `per-calendar status workflow, and optional CMS integrations.` becomes `per-calendar status workflow, and an optional Wagtail integration.`

(c) In section 1, the last bullet becomes:

```markdown
- Optional Wagtail snippet and StreamField chooser block
```

(d) Replace the whole of section 2, including its "A note on django-cotton" subsection, with:

```markdown
## 2. Requirements

- Python 3.12, 3.13 or 3.14
- Django 5.2, 6.0 or 6.1
- HTMX, loaded in your base template (tested with HTMX 2)
- `django-recurrence` and Pillow, installed as dependencies
- Tailwind CSS 4 in your project, for now (see "Styling")
- Optional: Wagtail 7.0 to 8.0

Every combination in this list is run in CI.
```

(e) In section 3, the `INSTALLED_APPS` block becomes:

```python
INSTALLED_APPS = [
    ...
    "django.contrib.sites",   # required
    "recurrence",
    "htmx_calendar",
]
```

(f) In section 3, directly before the subsection "Upgrading from `calendrier` (0.1.x)", add:

```markdown
### Upgrading from 0.3.x

0.4.0 dropped two dependencies and moved the component templates. See
"Upgrading from 0.3.x" in [CHANGELOG.md](CHANGELOG.md).
```

The spec requires that the README name neither of the two removed libraries, which is why this subsection points at the CHANGELOG.

(g) In section 6, replace the subsection "Overriding components" with:

```markdown
### Overriding components

Every piece of the UI is a template in `htmx_calendar/components/`
(`header_section.html`, `monthly_grid.html`, `monthly_day.html`,
`monthly_day_events.html`, `daily_grid.html`, `event_form_fields.html`,
`form_field.html`, …), pulled in with `{% include %}`. To change one, add a
template with the same path in a template directory or app that comes before
`htmx_calendar` in template loading order. An included template sees the
context of the template that includes it.
```

(h) In section 6, replace the paragraph that starts `**CSS custom properties**` and the CSS block under it with:

````markdown
### Styling

This describes 0.4.0 and is expected to change in a later release.

The calendar's templates are written with Tailwind CSS 4 utility classes and a
theme colour named `accent`. A host project needs:

1. Tailwind CSS 4.
2. An `accent` colour in its theme, for example:

   ```css
   @theme {
     --color-accent: #2563eb;
   }
   ```

3. The package's templates among the files Tailwind scans. Print their
   location:

   ```bash
   python -c "import htmx_calendar, pathlib; print(pathlib.Path(htmx_calendar.__file__).parent / 'templates')"
   ```

   and name that directory as a source in your stylesheet, as a path relative
   to the stylesheet:

   ```css
   @source "../path/to/site-packages/htmx_calendar/templates";
   ```

The event form is the exception: the package stylesheet styles it, and it
needs no Tailwind.
````

(i) Replace the whole of section 7 (djangoCMS integration) with:

```markdown
## 7. django CMS

The django CMS plugin is not maintained at present and is not tested. It was
last tested with 0.3.1. The code is still in the package (`cms_plugins.py`,
the `cms` extra).
```

(j) Directly before the settings reference section, add a new section, and renumber the settings reference to 10:

````markdown
## 9. Development

```bash
make dev            # first-time setup: create .venv (Python 3.12+), migrate and seed the sandboxes
make serve          # plain sandbox at http://localhost:8000/cal/demo/monthly/
make serve-wagtail  # Wagtail sandbox at http://localhost:8000/cal/demo/monthly/
make test           # core and Wagtail suites in the dev virtualenv
make test-matrix    # every supported Python/Django/Wagtail combination, through tox
```

Run `make help` for the full list of targets.
````

Run: `grep -n -i -e "cotton" -e "crispy" -e "calendrier-root" README.md`
Expected: no output.

- [ ] **Step 3: Add the 0.4.0 entry to `CHANGELOG.md`**

Directly above the line `## [0.3.1] — 2026-09-14`, add:

````markdown
## [0.4.0] — unreleased

### Breaking

- **Minimum versions are Python 3.12 and Django 5.2.** The supported and
  tested range is Python 3.12 to 3.14, Django 5.2, 6.0 and 6.1, and Wagtail
  7.0 to 8.0.
- **django-cotton is no longer used or required.** Components are plain
  templates pulled in with `{% include %}`, and they moved from `components/`
  to `htmx_calendar/components/`.
- **django-crispy-forms is no longer used or required.** The event form is
  laid out by `htmx_calendar/components/event_form_fields.html` and styled by
  the package stylesheet. `AddEventForm` has no `helper` attribute.
- **The day cell no longer takes slot content.** `monthly_day.html` receives
  the day as `d` and includes the new `monthly_day_events.html`.
- Removed two unused templates: `components/calendar_page.html` and
  `components/day_events.html`.
- `calendar_utils.WEEKDAYS_ABBR`, `WEEKDAYS`, `MONTHS_ABBR` and `MONTHS` are
  replaced by `weekday_names(abbreviated=…)` and `month_names(abbreviated=…)`.
- **django CMS support is frozen.** The plugin stays in the package but is not
  maintained or tested.

### Upgrading from 0.3.x

1. If your project does not use them itself, remove `django_cotton`,
   `COTTON_DIR`, `crispy_forms`, your crispy template pack and the `CRISPY_*`
   settings.
2. Move each template override from `components/<name>.html` to
   `htmx_calendar/components/<name>.html`.
3. In those overrides, rewrite each component call as an include. Attribute
   names in kebab-case become snake_case variable names:

   ```django
   {# 0.3.x #}
   <c-header-section mode=view_mode />

   {# 0.4.0 #}
   {% include "htmx_calendar/components/header_section.html" with mode=view_mode %}
   ```

4. An override of `monthly_day.html` reads the day from `d` (`d.date`,
   `d.is_today`, `d.is_in_current_month`, `d.events`) in place of the `date`,
   `day`, `is_today` and `is_in_current_month` attributes, and includes
   `htmx_calendar/components/monthly_day_events.html` where it had
   `{{ slot }}`.
5. The event form's markup changed. Tests or styles that target crispy's
   markup need updating; field names, ids and labels are unchanged.

### Fixed

- The modal dialog sat in the top-left corner under Tailwind CSS 4.
- "+N more", the week label and two status names were not translated.
- Weekday names were fixed at import time and ignored the request's language.
- The daily view showed a placeholder month panel titled "January 2022".
- A new event's duration reset to 0 when the form came back with an error,
  and an error on the duration had nowhere to appear.

### Changed

- The package is tested in six environments on every push (GitHub Actions).
- Core and Wagtail tests run without django CMS installed.
````

- [ ] **Step 4: Update `ROADMAP.md`**

Replace the row

```markdown
| Drop `django_cotton` as a hard dependency | ❌ | Declared as a dependency since 0.3.1; may become optional later |
```

with

```markdown
| Drop `django_cotton` | ✅ | Removed in 0.4.0; components are plain includes under `htmx_calendar/components/` |
```

Replace the row

```markdown
| Clarify / pin crispy-forms template pack | ❌ | Inconsistent across integrations |
```

with

```markdown
| Drop django-crispy-forms | ✅ | Removed in 0.4.0; the form is rendered by package templates |
| Declared and tested support range | ✅ | Python 3.12–3.14, Django 5.2–6.1, Wagtail 7.0–8.0; six tox environments in CI |
```

Directly under the heading `## DjangoCMS Integration`, add:

```markdown
Frozen since 0.4.0: not maintained or tested at present.
```

In the "Pre-PyPI Checklist", these three lines become:

```markdown
- [x] Drop `django_cotton` (0.4.0)
- [x] Drop django-crispy-forms (0.4.0)
- [x] CI (GitHub Actions)
```

(the first two replace the lines about cotton and the crispy pack; the third replaces `- [ ] CI (GitHub Actions)`).

- [ ] **Step 5: Update `CLAUDE.md`**

Replace the section "### Running tests" and its code block with:

````markdown
### Running tests

```bash
make test-core      # core unit tests (tests/core/)
make test-wagtail   # Wagtail integration tests (tests/integration/wagtail/)
make test           # both suites, in the dev virtualenv
make test-matrix    # every supported Python/Django/Wagtail combination (tox)
```

django CMS support is frozen: `tests/integration/cms/` is not part of
`make test` or CI. `make setup-cms`, then `make test-cms`, runs it by hand.
````

- [ ] **Step 6: Mark the two May specs**

In `docs/superpowers/specs/2026-05-23-template-customization-design.md`, the line `**Status:** Approved — ready for implementation planning` becomes:

```markdown
**Status:** Superseded in part by `2026-10-13-clean-base-design.md`, which removes cotton with flat paths under `htmx_calendar/components/` (no `full/` directory). The rest (variants, CSS custom properties, `data-cal-*` hooks, asset injection) is input to the rendering spec and is not approved for implementation as written.
```

In `docs/superpowers/specs/2026-05-27-event-rendering-design.md`, the same line becomes:

```markdown
**Status:** Not approved for implementation as written. Parts were overtaken by 0.3.1: the event summary exists as `event_detail`, and templates check permissions with `{% calendar_can %}`. The rest is input to the rendering spec; see `2026-10-13-clean-base-design.md`, section 7.
```

- [ ] **Step 7: Commit the docs**

```bash
git add README.md CHANGELOG.md ROADMAP.md CLAUDE.md pyproject.toml docs/superpowers/specs
git commit -m "docs: release notes, README and roadmap for 0.4.0"
```

- [ ] **Step 8: Run the whole range one last time**

Run: `.venv/bin/python -m pip install -e ".[dev]"`
Expected: `Successfully installed django-htmx-calendar-0.4.0` (among others).

Run: `make test`
Expected: both suites pass.

Run: `make test-matrix`
Expected: six environments `OK`.

Run: `make check-sandbox`
Expected: `Sandbox OK` twice.

- [ ] **Step 9: Inspect the wheel**

Build into a temporary directory outside the repository. This publishes nothing.

Run: `mktemp -d`
Call the directory it prints `TMP`.

Run: `.venv/bin/python -m pip wheel . --no-deps -w TMP`
Expected: `Successfully built django-htmx-calendar`. If the build rejects a classifier as unknown, delete that classifier line from `pyproject.toml`, rebuild, and mention it in the final report.

Run: `.venv/bin/python -m zipfile -l TMP/django_htmx_calendar-0.4.0-py3-none-any.whl`

Expected to be listed:

```
htmx_calendar/templates/htmx_calendar/components/monthly_grid.html
htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html
htmx_calendar/templates/htmx_calendar/components/form_field.html
htmx_calendar/static/htmx_calendar/htmx_calendar.css
htmx_calendar/locale/fr/LC_MESSAGES/django.mo
```

Expected to be absent: any path starting `htmx_calendar/tests/`, `htmx_calendar/templates/components/` or `htmx_calendar/templates/htmx_calendar/tests/`, and any path starting `tests/` or `sandbox/`.

- [ ] **Step 10: Check the two removed libraries are gone**

Run: `grep -rni -e "cotton" -e "crispy" htmx_calendar pyproject.toml tox.ini tests/core tests/conftest.py tests/settings/base.py tests/settings/wagtail.py`
Expected: no output.

Run: `.venv/bin/python -m pip show django-cotton django-crispy-forms`
Expected: `WARNING: Package(s) not found`.

- [ ] **Step 11: Run the frozen django CMS tests once, by hand**

Run: `make setup-cms`

Run: `make test-cms`

Record the result, whatever it is, by adding one line under "### Breaking" in the 0.4.0 entry of `CHANGELOG.md`, directly after the django CMS bullet. Use the real date and counts:

```markdown
  `make test-cms`, run by hand on 2026-MM-DD with django CMS <version>: <N> passed, <M> failed.
```

If tests fail, list their names in the final report. Do not fix them.

```bash
git add CHANGELOG.md pyproject.toml
git commit -m "docs: record the manual django CMS test run"
```

- [ ] **Step 12: Check the branch against the spec's acceptance criteria**

Run: `git merge-base --is-ancestor 2748d0d release/0.4.0`
Expected: exit status 0.

Run: `git merge-base --is-ancestor main release/0.4.0`
Expected: exit status 0.

Run: `git status --short`
Expected: no output.

Then read section 8 of the spec and confirm each line against the work. Every line must hold except "its first run happens when the owner pushes", which is the owner's.

- [ ] **Step 13: Stop and report to the owner**

Do not push, tag or publish. Report:

- the branch name and its tip (`git log --oneline -1`);
- the result of the six environments, and any environment that needed a setting or was reported;
- any render difference accepted in Task 3, with its reason;
- the result of the manual django CMS run;
- any classifier removed in Step 9;
- the owner's remaining steps: review `release/0.4.0`; fast-forward `main` to it and push; push the `v0.3.1` tag (it points at `2748d0d`); tag and push `v0.4.0`; build and upload to PyPI; delete `feat/calendar-renaud-launch`; set the release date in `CHANGELOG.md`.

---

## Noticed while planning, not in the spec

These are not part of this plan. Mention them in the final report so the owner can decide.

- `htmx_calendar/components/yearly_month.html` gives every day the same hard-coded attribute `datetime="2021-12-27"`.
- The start field of the event form is labelled "Dtstart": the form declares `dtstart` without a label, so the model's verbose name is not used.
- `show_time` is a model field but is not in the event form, so editors cannot set it.
