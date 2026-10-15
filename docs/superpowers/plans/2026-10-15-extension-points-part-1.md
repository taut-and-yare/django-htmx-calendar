# Extension points, part 1: renames, options chain, policy, views offered — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rename every `calendrier` leftover, add the per-calendar options chain, replace the permission function with a policy class enforced on every view, and let a calendar offer a subset of views.

**Architecture:** `htmx_calendar/options.py` resolves four per-calendar options through embed → calendar field → `CALENDAR_RULES` → `CALENDAR_DEFAULTS` → package default. `htmx_calendar/policy.py` holds the policy classes; `htmx_calendar/permissions.py` keeps the action constants and becomes a thin entry point (`can`, `visible_statuses`, `refuse`, the decorator). Views read both and put the resolved options in the template context as `cal_options`.

**Tech Stack:** Django 5.2–6.1 (callable model-field `choices`, available since Django 5.0), Wagtail 7.0–8.0 (optional), pytest-django, tox.

**Spec:** `docs/superpowers/specs/2026-10-15-extension-points-design.md`. This plan is part 1 of its section 8: sections 4.1, 4.4, 4.5, 4.6, 4.7 and 4.9, and the parts of 4.8 they need. Template sets (4.2) and labels (4.3) are parts 2 and 3.

## Global Constraints

- Settings take the prefix `CALENDAR_`; no `calendrier` name may remain outside `htmx_calendar/migrations/`.
- No compatibility layer for 0.3.1 or 0.4.0 (spec decision 11). The one allowance is a startup warning naming leftover `CALENDRIER_*` settings.
- Supported range unchanged: Python ≥3.12, Django ≥5.2, Wagtail ≥7.0; all six tox environments must pass.
- Action constants stay importable from `htmx_calendar.permissions`: `ACTION_VIEW`, `ACTION_ADD_EVENT`, `ACTION_EDIT_EVENT`, `ACTION_DELETE_EVENT`, `ACTION_PUBLISH_EVENT`, `ACTION_APPROVE_EVENT`.
- Option names and package defaults (spec 4.1): `template_set` = `""`, `label_providers` = `["categories"]`, `views` = `["monthly", "weekly", "daily", "yearly"]`, `default_view` = `"monthly"`.
- Test conventions from `CLAUDE.md`: pytest-django fixtures (`client`, `rf`, `settings`), no `override_settings`, imports at module top level.
- The JavaScript hooks of the event form are unchanged.
- The frozen django CMS files may change only where a rename requires it (`sandbox/djangocms/settings.py`).

## Review Focus

1. **A visitor refused `view` on an HTMX fragment** (prev/next inside an embedded private calendar). They expect the page to go to the login screen, not to see the login page swapped into the grid. Test in Task 4.
2. **A calendar offering a single view.** No view switcher, no empty mobile menu for visitors; the root URL redirects to that view; other views answer 404. Test in Task 5.
3. **A calendar row naming an option that is no longer registered** (a set removed from settings). The calendar must keep working with the next layer's value. Test in Task 2.
4. **A test or deployment changing `CALENDAR_POLICY` at runtime** (`settings` fixture). The new policy must take effect, not a cached old one. Test in Task 3.
5. **An anonymous user adding an event under a permissive policy.** The event is created with no author instead of crashing. Test in Task 4.

## Execution notes for this machine

- Run shell commands one at a time; stop at the first failure and report it.
- A shell hook rewrites commands through `rtk`; if pytest output looks wrong, rerun as `rtk proxy .venv/bin/python -m pytest <args>`.
- `grep` checks whose expected result is "no output" or `0` exit with status 1; that is the passing result.
- `manage.py` commands use `--settings=sandbox.plain.settings`: the test settings lack the messages app that Django's admin checks require.
- If `.venv/bin/python --version` reports 3.11, the owner has not recreated it yet: `make test` still runs on it, but `pip install -e` does not. Run `.venv/bin/python -m tox -e <env>` where a step needs the declared range.

## File structure

| Path | Responsibility |
|---|---|
| `htmx_calendar/actions.py` (new) | Action constants, shared by `permissions` and `policy` without an import cycle |
| `htmx_calendar/options.py` (new) | Registries, `CalendarOptions`, `calendar_options()`, choice functions for model fields |
| `htmx_calendar/fields.py` (new) | `ChoiceListField`: a JSON list edited as checkboxes with runtime choices |
| `htmx_calendar/policy.py` (new) | `CalendarPolicy`, `DefaultPolicy`, `ModelPermissionsPolicy`, `get_policy()` |
| `htmx_calendar/permissions.py` | Re-exports the constants; `can`, `visible_statuses`, `refuse`, `calendar_permission_required` |
| `htmx_calendar/checks.py` (new) | System checks for the `CALENDAR_*` settings |
| `htmx_calendar/templates/htmx_calendar/components/view_label.html` (new) | The translated name of a view, shared by the switchers |
| `tests/core/policies.py` (new, replaces `permission_checks.py`) | Policies used by tests |
| `tests/core/test_options.py`, `test_policy.py`, `test_access.py`, `test_views_offered.py`, `test_checks.py`, `test_admin.py` (new) | Tests per concern |

---

### Task 1: Rename the `calendrier` leftovers

**Files:**
- Modify: `htmx_calendar/context_processors.py`, `htmx_calendar/conf.py`, `htmx_calendar/templates/htmx_calendar/base.html`, the four `htmx_calendar/templates/htmx_calendar/*_calendar.html` pages, `htmx_calendar/static/htmx_calendar/htmx_calendar.css`, `htmx_calendar/services.py`, `htmx_calendar/wagtail_blocks.py`, `htmx_calendar/wagtail_hooks.py`, `tests/settings/base.py`, `sandbox/plain/settings.py`, `sandbox/wagtail/settings.py`, `sandbox/djangocms/settings.py`
- Test: `tests/core/test_context_processors.py`

**Interfaces:**
- Produces: context processor `htmx_calendar.context_processors.calendar`; context variable `calendar_base_template`; setting `CALENDAR_BASE_TEMPLATE`; template blocks `calendar_extra_head`, `calendar_content`, `calendar_dialog_content`.

- [ ] **Step 1: Rewrite the context processor test**

Replace `tests/core/test_context_processors.py` with:

```python
from htmx_calendar.context_processors import calendar as calendar_processor


def test_context_processor_defaults_to_base_html(rf, settings):
    settings.CALENDAR_BASE_TEMPLATE = "base.html"

    ctx = calendar_processor(rf.get("/"))

    assert ctx["calendar_base_template"] == "base.html"


def test_context_processor_reads_calendar_base_template(rf, settings):
    settings.CALENDAR_BASE_TEMPLATE = "myapp/base.html"

    ctx = calendar_processor(rf.get("/"))

    assert ctx["calendar_base_template"] == "myapp/base.html"
```

- [ ] **Step 2: Run it and see it fail**

Run: `.venv/bin/python -m pytest tests/core/test_context_processors.py -q`
Expected: collection error, `ImportError: cannot import name 'calendar'`.

- [ ] **Step 3: Rename the context processor**

Replace `htmx_calendar/context_processors.py` with:

```python
from django.conf import settings


def calendar(request):
    return {
        "calendar_base_template": getattr(
            settings, "CALENDAR_BASE_TEMPLATE", "base.html"
        ),
    }
```

Replace `htmx_calendar/conf.py` with:

```python
# Setting name constants — import these to avoid hardcoding strings.
SETTING_BASE_TEMPLATE = "CALENDAR_BASE_TEMPLATE"
SETTING_POLICY = "CALENDAR_POLICY"
SETTING_TEMPLATE_SETS = "CALENDAR_TEMPLATE_SETS"
SETTING_LABEL_PROVIDERS = "CALENDAR_LABEL_PROVIDERS"
SETTING_DEFAULTS = "CALENDAR_DEFAULTS"
SETTING_RULES = "CALENDAR_RULES"
```

- [ ] **Step 4: Rename in templates, settings, CSS and docstrings**

```bash
.venv/bin/python - <<'PY'
from pathlib import Path

templates = Path("htmx_calendar/templates/htmx_calendar")
for name in ["base", "monthly_calendar", "weekly_calendar", "daily_calendar", "yearly_calendar"]:
    path = templates / f"{name}.html"
    text = path.read_text()
    assert "calendrier_" in text, path
    path.write_text(text.replace("calendrier_", "calendar_"))

for rel in [
    "tests/settings/base.py",
    "sandbox/plain/settings.py",
    "sandbox/wagtail/settings.py",
    "sandbox/djangocms/settings.py",
]:
    path = Path(rel)
    text = path.read_text()
    text = text.replace(
        "htmx_calendar.context_processors.calendrier",
        "htmx_calendar.context_processors.calendar",
    )
    text = text.replace("CALENDRIER_BASE_TEMPLATE", "CALENDAR_BASE_TEMPLATE")
    text = text.replace("calendrier-tests", "htmx-calendar-tests")
    path.write_text(text)

css = Path("htmx_calendar/static/htmx_calendar/htmx_calendar.css")
text = css.read_text()
dead = (
    ".calendrier-root {\n"
    "  --cal-primary: #3b82f6;\n"
    "  --cal-border-radius: 0.5rem;\n"
    "  --cal-header-bg: #f9fafb;\n"
    "  --cal-text: #111827;\n"
    "  --cal-border: #e5e7eb;\n"
    "}\n\n"
)
assert text.startswith(dead)
css.write_text(text[len(dead):])

for rel, old, new in [
    ("htmx_calendar/services.py", "for the calendrier app.", "for htmx_calendar."),
    ("htmx_calendar/wagtail_blocks.py", "blocks for calendrier.", "blocks for htmx_calendar."),
    ("htmx_calendar/wagtail_hooks.py", "integration for calendrier.", "integration for htmx_calendar."),
]:
    path = Path(rel)
    text = path.read_text()
    assert text.count(old) == 1, rel
    path.write_text(text.replace(old, new))
print("ok")
PY
```

Expected: `ok`.

- [ ] **Step 5: Run the tests and check what is left**

Run: `make test`
Expected: both suites pass.

Run: `grep -rn -i "calendrier" htmx_calendar sandbox tests --include="*.py" --include="*.html" --include="*.css" --include="*.js" | grep -v "/migrations/"`
Expected: only lines in `htmx_calendar/permissions.py`, `htmx_calendar/apps.py`, `tests/core/permission_checks.py`, `tests/core/test_apps.py`, `tests/core/test_permissions.py` and `tests/core/test_views.py`, all about `CALENDRIER_PERMISSION_CHECK`. Task 3 removes them.

- [ ] **Step 6: Commit**

```bash
git add -A htmx_calendar tests sandbox
git commit -m "refactor: rename calendrier settings, context processor and template blocks"
```

---

### Task 2: The options chain and the calendar's option fields

**Files:**
- Create: `htmx_calendar/options.py`, `htmx_calendar/fields.py`, `htmx_calendar/migrations/0012_calendar_options.py` (generated), `tests/core/test_options.py`
- Modify: `htmx_calendar/models.py`

**Interfaces:**
- Produces, in `htmx_calendar.options`:
  - `VIEW_NAMES = ("monthly", "weekly", "daily", "yearly")`, `OPTION_NAMES = ("template_set", "label_providers", "views", "default_view")`, `PACKAGE_DEFAULTS` (dict), `BUILTIN_LABEL_PROVIDERS = {"categories": "htmx_calendar.labels.CategoryProvider"}`
  - `@dataclass(frozen=True) class CalendarOptions: template_set: str; label_providers: tuple[str, ...]; views: tuple[str, ...]; default_view: str`
  - `calendar_options(calendar, embed: dict | None = None) -> CalendarOptions`
  - `registered_template_sets() -> dict[str, str]`, `registered_label_providers() -> dict[str, str]`
  - `is_valid_option(name: str, value) -> bool`, `import_from_setting(path: str)`
  - `template_set_choices()`, `label_provider_choices()`, `view_choices()` (lists of `(value, label)`)
- Produces, in `htmx_calendar.fields`: `ChoiceListField(models.JSONField)` with keyword `choices_source`.
- Produces on `Calendar`: `template_set` (str, blank), `label_providers` (list), `views` (list), `default_view` (str, blank).

- [ ] **Step 1: Write the tests**

Create `tests/core/test_options.py`:

```python
import logging

import pytest

from htmx_calendar.options import PACKAGE_DEFAULTS
from htmx_calendar.options import CalendarOptions
from htmx_calendar.options import calendar_options

RULES = "tests.core.test_options.month_and_day_rule"
EMPTY_RULES = "tests.core.test_options.empty_rule"


def month_and_day_rule(calendar):  # noqa: ARG001
    return {"template_set": "rule-set", "views": ["monthly", "daily"]}


def empty_rule(calendar):  # noqa: ARG001
    return None


@pytest.fixture
def sets(settings):
    settings.CALENDAR_TEMPLATE_SETS = {
        "default-set": "Default set",
        "rule-set": "Rule set",
        "field-set": "Field set",
        "embed-set": "Embed set",
    }


@pytest.mark.django_db
def test_package_defaults_apply_without_settings(calendar):
    assert calendar_options(calendar) == CalendarOptions(
        template_set="",
        label_providers=("categories",),
        views=("monthly", "weekly", "daily", "yearly"),
        default_view="monthly",
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_settings_default_beats_package_default(calendar, settings):
    settings.CALENDAR_DEFAULTS = {"template_set": "default-set"}

    assert calendar_options(calendar).template_set == "default-set"


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_rule_beats_settings_default(calendar, settings):
    settings.CALENDAR_DEFAULTS = {"template_set": "default-set"}
    settings.CALENDAR_RULES = RULES

    assert calendar_options(calendar).template_set == "rule-set"


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_calendar_field_beats_rule(calendar, settings):
    settings.CALENDAR_RULES = RULES
    calendar.template_set = "field-set"

    assert calendar_options(calendar).template_set == "field-set"


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_embed_beats_calendar_field(calendar):
    calendar.template_set = "field-set"

    options = calendar_options(calendar, embed={"template_set": "embed-set"})

    assert options.template_set == "embed-set"


@pytest.mark.django_db
def test_blank_field_defers_to_the_next_layer(calendar, settings):
    settings.CALENDAR_RULES = RULES
    calendar.views = []

    assert calendar_options(calendar).views == ("monthly", "daily")


@pytest.mark.django_db
def test_rule_returning_none_is_ignored(calendar, settings):
    settings.CALENDAR_RULES = EMPTY_RULES

    assert calendar_options(calendar).views == tuple(PACKAGE_DEFAULTS["views"])


@pytest.mark.django_db
def test_unregistered_value_falls_back_with_a_warning(calendar, settings, caplog):
    settings.CALENDAR_TEMPLATE_SETS = {}
    calendar.template_set = "removed-set"

    with caplog.at_level(logging.WARNING, logger="htmx_calendar.options"):
        options = calendar_options(calendar)

    assert options.template_set == ""
    assert "removed-set" in caplog.text


@pytest.mark.django_db
def test_default_view_outside_views_falls_back_to_the_first_view(calendar):
    calendar.views = ["daily", "monthly"]
    calendar.default_view = "yearly"

    assert calendar_options(calendar).default_view == "daily"


@pytest.mark.django_db
@pytest.mark.usefixtures("sets")
def test_options_are_stored_on_the_calendar(calendar):
    calendar.template_set = "field-set"
    calendar.label_providers = ["categories"]
    calendar.views = ["monthly"]
    calendar.default_view = "monthly"
    calendar.save()
    calendar.refresh_from_db()

    assert calendar_options(calendar) == CalendarOptions(
        template_set="field-set",
        label_providers=("categories",),
        views=("monthly",),
        default_view="monthly",
    )
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_options.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'htmx_calendar.options'`.

- [ ] **Step 3: Write `htmx_calendar/options.py`**

```python
"""Per-calendar options and the chain that resolves them.

Each option is looked up, in order, in: the embed (a template tag, a Wagtail
block or page, an HTMX request), the calendar's own field, the project rule
(``CALENDAR_RULES``), the project defaults (``CALENDAR_DEFAULTS``) and the
package defaults. Blank values defer to the next layer; values naming
something that is not registered are skipped with a warning.
"""

import logging
from dataclasses import dataclass
from importlib import import_module

from django.conf import settings
from django.utils.translation import gettext_lazy as _

logger = logging.getLogger(__name__)

VIEW_NAMES = ("monthly", "weekly", "daily", "yearly")
OPTION_NAMES = ("template_set", "label_providers", "views", "default_view")
BUILTIN_LABEL_PROVIDERS = {"categories": "htmx_calendar.labels.CategoryProvider"}
PACKAGE_DEFAULTS = {
    "template_set": "",
    "label_providers": ["categories"],
    "views": list(VIEW_NAMES),
    "default_view": "monthly",
}


@dataclass(frozen=True)
class CalendarOptions:
    template_set: str
    label_providers: tuple[str, ...]
    views: tuple[str, ...]
    default_view: str


def import_from_setting(path):
    """Import the object a dotted path names."""
    module_path, attr = path.rsplit(".", 1)
    return getattr(import_module(module_path), attr)


def registered_template_sets():
    return dict(getattr(settings, "CALENDAR_TEMPLATE_SETS", {}))


def registered_label_providers():
    return {
        **BUILTIN_LABEL_PROVIDERS,
        **getattr(settings, "CALENDAR_LABEL_PROVIDERS", {}),
    }


def template_set_choices():
    return [("", _("Package templates")), *registered_template_sets().items()]


def label_provider_choices():
    return [(name, name) for name in registered_label_providers()]


def view_choices():
    return [
        ("monthly", _("Month")),
        ("weekly", _("Week")),
        ("daily", _("Day")),
        ("yearly", _("Year")),
    ]


def is_valid_option(name, value):
    """Return whether ``value`` is acceptable for option ``name``."""
    if name == "template_set":
        return value == "" or value in registered_template_sets()
    if name == "label_providers":
        providers = registered_label_providers()
        return isinstance(value, list | tuple) and all(v in providers for v in value)
    if name == "views":
        return (
            isinstance(value, list | tuple)
            and len(value) > 0
            and all(v in VIEW_NAMES for v in value)
        )
    if name == "default_view":
        return value in VIEW_NAMES
    return False


def _is_set(value):
    return value not in (None, "", [], ())


def _rule_values(calendar):
    path = getattr(settings, "CALENDAR_RULES", None)
    if not path:
        return {}
    return import_from_setting(path)(calendar) or {}


def calendar_options(calendar, embed=None):
    """Resolve the four options of ``calendar`` through the chain."""
    layers = [
        ("embed", embed or {}),
        ("calendar", {name: getattr(calendar, name) for name in OPTION_NAMES}),
        ("CALENDAR_RULES", _rule_values(calendar)),
        ("CALENDAR_DEFAULTS", getattr(settings, "CALENDAR_DEFAULTS", {})),
    ]
    resolved = {}
    for name in OPTION_NAMES:
        resolved[name] = PACKAGE_DEFAULTS[name]
        for source, values in layers:
            value = values.get(name)
            if not _is_set(value):
                continue
            if is_valid_option(name, value):
                resolved[name] = value
                break
            logger.warning(
                "Calendar %s: %s %r from %s is not registered; ignored.",
                calendar.pk,
                name,
                value,
                source,
            )
    views = tuple(resolved["views"])
    default_view = resolved["default_view"]
    if default_view not in views:
        default_view = views[0]
    return CalendarOptions(
        template_set=resolved["template_set"],
        label_providers=tuple(resolved["label_providers"]),
        views=views,
        default_view=default_view,
    )
```

- [ ] **Step 4: Write `htmx_calendar/fields.py`**

```python
from django import forms
from django.db import models
from django.utils.text import capfirst


class ChoiceListField(models.JSONField):
    """A JSON list of names, edited as checkboxes.

    ``choices_source`` is a callable returning ``(value, label)`` pairs. It is
    called when a form is built, so the choices follow the settings without
    a migration.
    """

    def __init__(self, *args, choices_source=None, **kwargs):
        self.choices_source = choices_source
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["choices_source"] = self.choices_source
        return name, path, args, kwargs

    def formfield(self, **kwargs):  # noqa: ARG002
        return forms.MultipleChoiceField(
            choices=self.choices_source,
            widget=forms.CheckboxSelectMultiple,
            required=not self.blank,
            label=capfirst(self.verbose_name),
            help_text=self.help_text,
        )
```

- [ ] **Step 5: Add the fields to `Calendar`**

In `htmx_calendar/models.py`, add to the imports:

```python
from .fields import ChoiceListField
from .options import label_provider_choices
from .options import template_set_choices
from .options import view_choices
```

and in `class Calendar`, after `slug`:

```python
    template_set = models.CharField(
        _("template set"),
        max_length=50,
        blank=True,
        choices=template_set_choices,
    )
    label_providers = ChoiceListField(
        _("label sources"),
        blank=True,
        default=list,
        choices_source=label_provider_choices,
    )
    views = ChoiceListField(
        _("views offered"),
        blank=True,
        default=list,
        choices_source=view_choices,
    )
    default_view = models.CharField(
        _("default view"),
        max_length=10,
        blank=True,
        choices=view_choices,
    )
```

- [ ] **Step 6: Generate the migration**

Run: `.venv/bin/python manage.py makemigrations htmx_calendar --name calendar_options --settings=sandbox.plain.settings`
Expected: `Migrations for 'htmx_calendar':` and `0012_calendar_options.py` with four `Add field` lines.

Run: `.venv/bin/python manage.py makemigrations htmx_calendar --check --dry-run --settings=sandbox.plain.settings`
Expected: `No changes detected in app 'htmx_calendar'`.

- [ ] **Step 7: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_options.py -q`
Expected: 10 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 8: Commit**

```bash
git add htmx_calendar/options.py htmx_calendar/fields.py htmx_calendar/models.py htmx_calendar/migrations/0012_calendar_options.py tests/core/test_options.py
git commit -m "feat: per-calendar options resolved through embed, field, rule and defaults"
```

---

### Task 3: The policy replaces the permission function

**Files:**
- Create: `htmx_calendar/actions.py`, `htmx_calendar/policy.py`, `htmx_calendar/migrations/0013_event_author_and_publish_permission.py` (generated), `tests/core/policies.py`, `tests/core/test_policy.py`
- Modify: `htmx_calendar/permissions.py`, `htmx_calendar/models.py`, `htmx_calendar/forms.py`, `htmx_calendar/templatetags/cal_tags.py`, `htmx_calendar/apps.py`, `htmx_calendar/views.py`, `tests/core/test_permissions.py`, `tests/core/test_views.py`, `tests/core/test_forms.py`, `tests/core/test_templatetags.py`
- Delete: `tests/core/permission_checks.py`, `tests/core/test_apps.py`

**Interfaces:**
- Consumes: nothing from Tasks 1–2.
- Produces:
  - `htmx_calendar.policy`: `CalendarPolicy` with `can(self, user, action, calendar, event=None) -> bool` and `visible_statuses(self, user, calendar) -> set[str]`; `DefaultPolicy`; `ModelPermissionsPolicy`; `get_policy() -> CalendarPolicy` (cached, reset when `CALENDAR_POLICY` changes).
  - `htmx_calendar.permissions`: the action constants, `can(user, action, calendar, event=None) -> bool`, `visible_statuses(user, calendar) -> set[str]`, `refuse(request) -> HttpResponse` (raises `PermissionDenied` for authenticated users), `calendar_permission_required(action)`.
  - `Event.created_by` (nullable user FK); permission `htmx_calendar.publish_event`.
  - `AddEventForm.save(commit=True, status=None, created_by=None)`.
  - `{% calendar_can calendar action event=None as name %}`.
  - Test policies in `tests/core/policies.py`: `GrantAllPolicy`, `GrantAddOnlyPolicy`, `PrivatePolicy` (view for authenticated users only, nothing else), `NobodyPolicy` (refuses everything), `RecordingPolicy` (allows everything, records `(action, event)` in the class list `calls`).

- [ ] **Step 1: Write the test policies**

Create `tests/core/policies.py`:

```python
"""Policies that tests select through CALENDAR_POLICY."""

from htmx_calendar.permissions import ACTION_ADD_EVENT
from htmx_calendar.permissions import ACTION_VIEW
from htmx_calendar.policy import CalendarPolicy


class GrantAllPolicy(CalendarPolicy):
    """Allow every action, whatever the user's staff status."""

    def can(self, user, action, calendar, event=None):
        return True


class GrantAddOnlyPolicy(CalendarPolicy):
    """Allow viewing and adding events, but not publishing or editing them."""

    def can(self, user, action, calendar, event=None):
        return action in {ACTION_VIEW, ACTION_ADD_EVENT}


class PrivatePolicy(CalendarPolicy):
    """Only authenticated users may view; nobody may write."""

    def can(self, user, action, calendar, event=None):
        return action == ACTION_VIEW and user.is_authenticated


class NobodyPolicy(CalendarPolicy):
    """Refuse everything."""

    def can(self, user, action, calendar, event=None):
        return False


class RecordingPolicy(CalendarPolicy):
    """Allow everything and record each ``(action, event)`` asked about."""

    calls = []

    def can(self, user, action, calendar, event=None):
        RecordingPolicy.calls.append((action, event))
        return True
```

- [ ] **Step 2: Write the policy tests**

Create `tests/core/test_policy.py`:

```python
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.models import Permission

from htmx_calendar.models import EventInCalendar
from htmx_calendar.permissions import ACTION_ADD_EVENT
from htmx_calendar.permissions import ACTION_APPROVE_EVENT
from htmx_calendar.permissions import ACTION_DELETE_EVENT
from htmx_calendar.permissions import ACTION_EDIT_EVENT
from htmx_calendar.permissions import ACTION_PUBLISH_EVENT
from htmx_calendar.permissions import ACTION_VIEW
from htmx_calendar.policy import DefaultPolicy
from htmx_calendar.policy import ModelPermissionsPolicy
from htmx_calendar.policy import get_policy

WRITE_ACTIONS = [
    ACTION_ADD_EVENT,
    ACTION_EDIT_EVENT,
    ACTION_DELETE_EVENT,
    ACTION_PUBLISH_EVENT,
    ACTION_APPROVE_EVENT,
]
ALL_STATUSES = set(EventInCalendar.Status.values)
PUBLISHED_ONLY = {EventInCalendar.Status.PUBLISHED}


@pytest.mark.django_db
def test_default_policy_lets_everyone_view(calendar, regular_user):
    policy = DefaultPolicy()

    assert policy.can(AnonymousUser(), ACTION_VIEW, calendar) is True
    assert policy.can(regular_user, ACTION_VIEW, calendar) is True


@pytest.mark.django_db
@pytest.mark.parametrize("action", WRITE_ACTIONS)
def test_default_policy_lets_active_staff_write(calendar, staff_user, regular_user, action):
    policy = DefaultPolicy()

    assert policy.can(staff_user, action, calendar) is True
    assert policy.can(regular_user, action, calendar) is False


@pytest.mark.django_db
def test_default_policy_refuses_inactive_staff(calendar, staff_user):
    staff_user.is_active = False

    assert DefaultPolicy().can(staff_user, ACTION_ADD_EVENT, calendar) is False


@pytest.mark.django_db
def test_default_policy_shows_unpublished_events_to_editors_only(
    calendar,
    staff_user,
    regular_user,
):
    policy = DefaultPolicy()

    assert policy.visible_statuses(staff_user, calendar) == ALL_STATUSES
    assert policy.visible_statuses(regular_user, calendar) == PUBLISHED_ONLY
    assert policy.visible_statuses(AnonymousUser(), calendar) == PUBLISHED_ONLY


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("action", "codename"),
    [
        (ACTION_ADD_EVENT, "add_event"),
        (ACTION_EDIT_EVENT, "change_event"),
        (ACTION_DELETE_EVENT, "delete_event"),
        (ACTION_PUBLISH_EVENT, "publish_event"),
        (ACTION_APPROVE_EVENT, "publish_event"),
    ],
)
def test_model_permissions_policy_follows_django_permissions(
    calendar,
    regular_user,
    action,
    codename,
):
    policy = ModelPermissionsPolicy()
    assert policy.can(regular_user, action, calendar) is False

    regular_user.user_permissions.add(
        Permission.objects.get(
            codename=codename,
            content_type__app_label="htmx_calendar",
        ),
    )
    reloaded = get_user_model().objects.get(pk=regular_user.pk)

    assert policy.can(reloaded, action, calendar) is True


@pytest.mark.django_db
def test_model_permissions_policy_lets_everyone_view(calendar):
    assert ModelPermissionsPolicy().can(AnonymousUser(), ACTION_VIEW, calendar) is True


def test_changing_the_setting_changes_the_policy(settings):
    settings.CALENDAR_POLICY = "htmx_calendar.policy.ModelPermissionsPolicy"
    assert isinstance(get_policy(), ModelPermissionsPolicy)

    settings.CALENDAR_POLICY = "htmx_calendar.policy.DefaultPolicy"
    assert isinstance(get_policy(), DefaultPolicy)
```

Replace `tests/core/test_permissions.py` with:

```python
import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.http import HttpResponse

from htmx_calendar.permissions import ACTION_ADD_EVENT
from htmx_calendar.permissions import ACTION_VIEW
from htmx_calendar.permissions import calendar_permission_required
from htmx_calendar.permissions import can

GRANT_ALL = "tests.core.policies.GrantAllPolicy"


@pytest.mark.django_db
def test_can_uses_the_default_policy(calendar, staff_user, regular_user):
    assert can(staff_user, ACTION_ADD_EVENT, calendar) is True
    assert can(regular_user, ACTION_ADD_EVENT, calendar) is False
    assert can(AnonymousUser(), ACTION_VIEW, calendar) is True


@pytest.mark.django_db
def test_can_uses_the_configured_policy(calendar, regular_user, settings):
    settings.CALENDAR_POLICY = GRANT_ALL

    assert can(regular_user, ACTION_ADD_EVENT, calendar) is True


@pytest.mark.django_db
def test_decorator_injects_calendar_kwarg(site, calendar, staff_user, rf):
    request = rf.get("/")
    request.user = staff_user
    request.site = site
    received = {}

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, *, calendar, **kwargs):
        received["calendar"] = calendar
        return HttpResponse("ok")

    response = my_view(request, calendar_slug=calendar.slug)

    assert response.status_code == 200  # noqa: PLR2004
    assert received["calendar"].pk == calendar.pk


@pytest.mark.django_db
def test_decorator_redirects_unauthenticated(site, calendar, rf):
    request = rf.get("/")
    request.user = AnonymousUser()
    request.site = site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        return HttpResponse("ok")

    response = my_view(request, calendar_slug=calendar.slug)

    assert response.status_code == 302  # noqa: PLR2004
    assert "/accounts/login/" in response["Location"]


@pytest.mark.django_db
def test_decorator_raises_403_for_unauthorized(site, calendar, regular_user, rf):
    request = rf.get("/")
    request.user = regular_user
    request.site = site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        return HttpResponse("ok")

    with pytest.raises(PermissionDenied):
        my_view(request, calendar_slug=calendar.slug)


@pytest.mark.django_db
def test_decorator_returns_404_for_wrong_site_calendar(
    site,
    other_site,
    calendar,
    staff_user,
    rf,
):
    request = rf.get("/")
    request.user = staff_user
    request.site = other_site

    @calendar_permission_required(ACTION_ADD_EVENT)
    def my_view(request, calendar_slug, **kwargs):
        return HttpResponse("ok")

    with pytest.raises(Http404):
        my_view(request, calendar_slug=calendar.slug)
```

Append to `tests/core/test_forms.py` (its imports already include `EVENT_TYPE_ONE_OFF`, `AddEventForm` and `Calendar`):

```python
@pytest.mark.django_db
def test_add_event_form_records_the_author_of_a_new_event(django_site1, staff_user):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "Authored",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors

    event = form.save(created_by=staff_user)

    assert event.created_by == staff_user


@pytest.mark.django_db
def test_add_event_form_keeps_the_author_when_editing(
    django_site1,
    staff_user,
    regular_user,
):
    cal = Calendar.objects.create(site=django_site1, name="Culture", slug="culture")
    data = {
        "event_type": EVENT_TYPE_ONE_OFF,
        "title": "Authored",
        "dtstart": "2026-02-10T10:00",
        "duration": 60,
    }
    form = AddEventForm(data, calendar=cal)
    assert form.is_valid(), form.errors
    event = form.save(created_by=staff_user)

    edit = AddEventForm({**data, "title": "Renamed"}, instance=event, calendar=cal)
    assert edit.is_valid(), edit.errors
    edit.save(created_by=regular_user)
    event.refresh_from_db()

    assert event.created_by == staff_user
```

Append to `tests/core/test_templatetags.py`, and add `from tests.core.policies import RecordingPolicy` to its imports:

```python
EDIT_EVENT_TEMPLATE = (
    "{% load cal_tags %}"
    '{% calendar_can calendar "edit_event" event=event as can_edit %}{{ can_edit }}'
)


@pytest.mark.django_db
def test_calendar_can_passes_the_event_to_the_policy(  # noqa: PLR0913
    rf,
    calendar,
    staff_user,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = "tests.core.policies.RecordingPolicy"
    RecordingPolicy.calls.clear()
    event = event_factory(site=calendar.site)
    request = rf.get("/")
    request.user = staff_user

    Template(EDIT_EVENT_TEMPLATE).render(
        Context({"request": request, "calendar": calendar, "event": event}),
    )

    assert ("edit_event", event) in RecordingPolicy.calls
```

In `tests/core/test_views.py`, the two constants become:

```python
GRANT_ALL = "tests.core.policies.GrantAllPolicy"
GRANT_ADD_ONLY = "tests.core.policies.GrantAddOnlyPolicy"
```

and both `settings.CALENDRIER_PERMISSION_CHECK = …` lines become `settings.CALENDAR_POLICY = …` with the same right-hand side.

Run: `git rm -q tests/core/permission_checks.py tests/core/test_apps.py`

- [ ] **Step 3: Run the tests and see them fail**

Run: `.venv/bin/python -m pytest tests/core -q`
Expected: collection errors, `ModuleNotFoundError: No module named 'htmx_calendar.policy'`.

- [ ] **Step 4: Write `htmx_calendar/actions.py`**

```python
"""Actions a permission policy decides on."""

ACTION_VIEW = "view"
ACTION_ADD_EVENT = "add_event"
ACTION_EDIT_EVENT = "edit_event"
ACTION_DELETE_EVENT = "delete_event"
ACTION_PUBLISH_EVENT = "publish_event"
ACTION_APPROVE_EVENT = "approve_event"

WRITE_ACTIONS = frozenset({
    ACTION_ADD_EVENT,
    ACTION_EDIT_EVENT,
    ACTION_DELETE_EVENT,
    ACTION_PUBLISH_EVENT,
    ACTION_APPROVE_EVENT,
})
```

- [ ] **Step 5: Write `htmx_calendar/policy.py`**

```python
"""Permission policies: who may do what with a calendar and its events.

``CALENDAR_POLICY`` names the policy class; ``DefaultPolicy`` is used when it
is not set. Subclass ``CalendarPolicy`` and override what you need.
"""

from functools import cache

from django.conf import settings
from django.core.signals import setting_changed

from .actions import ACTION_ADD_EVENT
from .actions import ACTION_APPROVE_EVENT
from .actions import ACTION_DELETE_EVENT
from .actions import ACTION_EDIT_EVENT
from .actions import ACTION_PUBLISH_EVENT
from .actions import ACTION_VIEW
from .models import EventInCalendar
from .options import import_from_setting

DEFAULT_POLICY = "htmx_calendar.policy.DefaultPolicy"


class CalendarPolicy:
    """Base class for policies."""

    def can(self, user, action, calendar, event=None):
        """Return whether ``user`` may perform ``action``.

        ``event`` is given for actions on an existing event.
        """
        raise NotImplementedError

    def visible_statuses(self, user, calendar):
        """Return the membership statuses ``user`` sees on ``calendar``.

        Users who may edit events see every status; others see published
        events only.
        """
        if self.can(user, ACTION_EDIT_EVENT, calendar):
            return set(EventInCalendar.Status.values)
        return {EventInCalendar.Status.PUBLISHED}


class DefaultPolicy(CalendarPolicy):
    """Everyone may view; active staff may do everything else."""

    def can(self, user, action, calendar, event=None):
        if action == ACTION_VIEW:
            return True
        return bool(
            getattr(user, "is_active", False) and getattr(user, "is_staff", False),
        )


class ModelPermissionsPolicy(CalendarPolicy):
    """Everyone may view; writing follows Django's permissions on events.

    Wagtail's group permissions screen can grant these permissions.
    """

    PERMISSIONS = {
        ACTION_ADD_EVENT: "htmx_calendar.add_event",
        ACTION_EDIT_EVENT: "htmx_calendar.change_event",
        ACTION_DELETE_EVENT: "htmx_calendar.delete_event",
        ACTION_PUBLISH_EVENT: "htmx_calendar.publish_event",
        ACTION_APPROVE_EVENT: "htmx_calendar.publish_event",
    }

    def can(self, user, action, calendar, event=None):
        if action == ACTION_VIEW:
            return True
        permission = self.PERMISSIONS.get(action)
        return bool(permission and user.has_perm(permission))


@cache
def get_policy():
    """Return the configured policy instance."""
    path = getattr(settings, "CALENDAR_POLICY", None) or DEFAULT_POLICY
    return import_from_setting(path)()


def _forget_policy(*, setting, **kwargs):
    if setting == "CALENDAR_POLICY":
        get_policy.cache_clear()


setting_changed.connect(_forget_policy)
```

- [ ] **Step 6: Rewrite `htmx_calendar/permissions.py`**

```python
"""Permission checks used by the calendar's views and templates.

The rules live in the policy named by ``CALENDAR_POLICY`` (see
``htmx_calendar.policy``). This module is the entry point the package calls,
and keeps the action constants importable from here.
"""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from .actions import ACTION_ADD_EVENT
from .actions import ACTION_APPROVE_EVENT
from .actions import ACTION_DELETE_EVENT
from .actions import ACTION_EDIT_EVENT
from .actions import ACTION_PUBLISH_EVENT
from .actions import ACTION_VIEW
from .actions import WRITE_ACTIONS
from .models import Calendar
from .policy import get_policy

__all__ = [
    "ACTION_ADD_EVENT",
    "ACTION_APPROVE_EVENT",
    "ACTION_DELETE_EVENT",
    "ACTION_EDIT_EVENT",
    "ACTION_PUBLISH_EVENT",
    "ACTION_VIEW",
    "WRITE_ACTIONS",
    "calendar_permission_required",
    "can",
    "refuse",
    "visible_statuses",
]


def can(user, action, calendar, event=None):
    """Return whether ``user`` may perform ``action`` on ``calendar``."""
    return get_policy().can(user, action, calendar, event)


def visible_statuses(user, calendar):
    """Return the membership statuses ``user`` may see on ``calendar``."""
    return get_policy().visible_statuses(user, calendar)


def refuse(request):
    """Answer a refused request.

    Authenticated users get 403. Anonymous users are sent to the login page;
    for an HTMX request that is an ``HX-Redirect`` header, so the browser
    leaves the page instead of swapping the login form into the grid.
    """
    if request.user.is_authenticated:
        raise PermissionDenied
    next_url = request.headers.get("HX-Current-URL") or request.get_full_path()
    login = redirect_to_login(next_url)
    if request.headers.get("HX-Request") == "true":
        return HttpResponse(status=204, headers={"HX-Redirect": login["Location"]})
    return login


def calendar_permission_required(action):
    """Resolve the calendar by slug on ``request.site`` and check ``action``.

    Usage::

        @calendar_permission_required(ACTION_ADD_EVENT)
        def my_view(request, calendar_slug, *, calendar, **kwargs): ...

    A calendar of another site answers 404. A refused request is answered by
    ``refuse``. The calendar is passed to the view as ``calendar``.
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, calendar_slug, *args, **kwargs):
            calendar = get_object_or_404(
                Calendar,
                slug=calendar_slug,
                site=request.site,
            )
            if not can(request.user, action, calendar):
                return refuse(request)
            return view_func(request, calendar_slug, *args, calendar=calendar, **kwargs)

        return _wrapped

    return decorator
```

- [ ] **Step 7: Add the author and the publish permission to `Event`**

In `htmx_calendar/models.py`, add `from django.conf import settings` to the imports, and in `class Event`, after `photo`:

```python
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("created by"),
    )

    class Meta:
        permissions = [("publish_event", _("Can publish events"))]
```

Run: `.venv/bin/python manage.py makemigrations htmx_calendar --name event_author_and_publish_permission --settings=sandbox.plain.settings`
Expected: `0013_event_author_and_publish_permission.py` with `Add field created_by` and `Change Meta options on event`.

- [ ] **Step 8: Record the author in the form**

In `htmx_calendar/forms.py`, `save` becomes:

```python
    def save(self, commit=True, status=None, created_by=None):  # noqa: FBT002
        """Save the event and ensure its membership in the form's calendar.

        ``status`` only applies when the membership is created, and
        ``created_by`` only when the event is; editing keeps both.
        """
        instance = super().save(commit=False)
        if instance.pk is None and created_by is not None:
            instance.created_by = created_by
```

followed by the method's existing body from `# Required tenant/site` onward, unchanged.

- [ ] **Step 9: Point the tag, the app config and the views at the policy**

In `htmx_calendar/templatetags/cal_tags.py`, the import `from htmx_calendar.permissions import check_permission` becomes `from htmx_calendar.permissions import can`, and `calendar_can` becomes:

```python
@register.simple_tag(takes_context=True)
def calendar_can(context, calendar, action, event=None):
    """Return whether the current user may perform ``action`` on ``calendar``.

    Usage::

        {% calendar_can calendar "add_event" as can_add %}
        {% calendar_can calendar "edit_event" event=e as can_edit %}

    Relies on the ``request`` context processor; without a request (or a
    calendar) it answers False.
    """
    request = context.get("request")
    user = getattr(request, "user", None)
    if user is None or calendar is None:
        return False
    return can(user, action, calendar, event)
```

Replace `htmx_calendar/apps.py` with:

```python
from django.apps import AppConfig


class HtmxCalendarConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "htmx_calendar"
    verbose_name = "HTMX Calendar"
```

In `htmx_calendar/views.py`, in the `from .permissions import (…)` block, replace `check_permission,` with `can,`, and rewrite the four calls, keeping their meaning (the event is passed in Task 4):

- `check_permission(request.user, calendar, ACTION_PUBLISH_EVENT)` → `can(request.user, ACTION_PUBLISH_EVENT, calendar)`
- each `check_permission(request.user, calendar, ACTION_EDIT_EVENT)` → `can(request.user, ACTION_EDIT_EVENT, calendar)`

Run: `grep -rn -e "check_permission" -e "default_permission_check" -e "PERMISSION_CHECK" -i -e "calendrier" htmx_calendar tests sandbox --include="*.py" --include="*.html" | grep -v "/migrations/"`
Expected: no output.

- [ ] **Step 10: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_policy.py tests/core/test_permissions.py -q`
Expected: all pass.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 11: Commit**

```bash
git add -A htmx_calendar tests
git commit -m "feat: permission policy classes replace CALENDRIER_PERMISSION_CHECK"
```

---

### Task 4: Enforce the policy in every view

**Files:**
- Modify: `htmx_calendar/views.py`, `htmx_calendar/services.py`, `htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html`, `htmx_calendar/templates/htmx_calendar/components/weekly_grid.html`, `htmx_calendar/templates/htmx_calendar/components/daily_grid.html`, `htmx_calendar/static/htmx_calendar/htmx_calendar.css`
- Test: `tests/core/test_access.py`

**Interfaces:**
- Consumes: `can`, `visible_statuses`, `refuse`, `calendar_permission_required` (Task 3); `tests/core/policies.py` (Task 3); `tests/core/helpers.py`.
- Produces: `get_daily_context`, `get_weekly_context`, `get_monthly_context`, `get_yearly_context` each accept `statuses: set[str] | None = None`. `views._render_grid(request, calendar, mode, build_context, **date_kwargs)`. Event elements of unpublished events carry `data-cal-status="<status>"`.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_access.py`:

```python
from datetime import datetime
from http import HTTPStatus

import pytest
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.models import Event
from htmx_calendar.models import EventInCalendar
from htmx_calendar.permissions import ACTION_DELETE_EVENT
from htmx_calendar.permissions import ACTION_EDIT_EVENT
from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import post_add_event
from tests.core.policies import RecordingPolicy

PRIVATE = "tests.core.policies.PrivatePolicy"
NOBODY = "tests.core.policies.NobodyPolicy"
GRANT_ALL = "tests.core.policies.GrantAllPolicy"
RECORDING = "tests.core.policies.RecordingPolicy"
GRID_VIEWS = ["monthly", "weekly", "daily", "yearly"]


def _grid_url(calendar, mode):
    return reverse(f"htmx_calendar:{mode}", kwargs={"calendar_slug": calendar.slug})


def _march_10(hour):
    tz = timezone.get_current_timezone()
    return timezone.make_aware(datetime(2026, 3, 10, hour, 0), tz)  # noqa: DTZ001


def _march_fragment(client, calendar):
    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": calendar.slug, "year": 2026, "month": 3},
    )
    return client.get(url, HTTP_HX_REQUEST="true").content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("mode", GRID_VIEWS)
def test_private_grid_sends_anonymous_visitors_to_login(client, calendar, settings, mode):
    settings.CALENDAR_POLICY = PRIVATE

    resp = client.get(_grid_url(calendar, mode))

    assert resp.status_code == HTTPStatus.FOUND
    assert resp["Location"].startswith("/accounts/login/")


@pytest.mark.django_db
@pytest.mark.parametrize("mode", GRID_VIEWS)
def test_private_grid_redirects_htmx_requests_with_hx_redirect(
    client,
    calendar,
    settings,
    mode,
):
    settings.CALENDAR_POLICY = PRIVATE

    resp = client.get(
        _grid_url(calendar, mode),
        HTTP_HX_REQUEST="true",
        HTTP_HX_CURRENT_URL="http://testserver/agenda/",
    )

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert resp["HX-Redirect"].startswith("/accounts/login/")
    assert "agenda" in resp["HX-Redirect"]


@pytest.mark.django_db
@pytest.mark.parametrize("mode", GRID_VIEWS)
def test_private_grid_opens_for_logged_in_users(
    client,
    calendar,
    regular_user,
    settings,
    mode,
):
    settings.CALENDAR_POLICY = PRIVATE
    client.force_login(regular_user)

    assert client.get(_grid_url(calendar, mode)).status_code == HTTPStatus.OK


@pytest.mark.django_db
@pytest.mark.parametrize("mode", GRID_VIEWS)
def test_refused_logged_in_users_get_403(client, calendar, regular_user, settings, mode):
    settings.CALENDAR_POLICY = NOBODY
    client.force_login(regular_user)

    assert client.get(_grid_url(calendar, mode)).status_code == HTTPStatus.FORBIDDEN


@pytest.mark.django_db
def test_event_summary_checks_view(client, calendar, event_factory, settings):
    event = linked_event(event_factory, calendar)
    settings.CALENDAR_POLICY = PRIVATE

    resp = client.get(event_url("event_detail", calendar, event))

    assert resp.status_code == HTTPStatus.FOUND


@pytest.mark.django_db
def test_grids_show_unpublished_events_to_editors_marked(
    client,
    calendar,
    staff_user,
    event_factory,
):
    linked_event(
        event_factory,
        calendar,
        title="Draft concert",
        dtstart=_march_10(9),
        status=EventInCalendar.Status.PENDING,
    )

    anonymous_body = _march_fragment(client, calendar)
    client.force_login(staff_user)
    staff_body = _march_fragment(client, calendar)

    assert "Draft concert" not in anonymous_body
    assert "Draft concert" in staff_body
    assert 'data-cal-status="pending"' in staff_body


@pytest.mark.django_db
def test_published_events_carry_no_status_mark(client, calendar, staff_user, event_factory):
    linked_event(event_factory, calendar, title="Concert", dtstart=_march_10(9))
    client.force_login(staff_user)

    body = _march_fragment(client, calendar)

    assert "Concert" in body
    assert "data-cal-status" not in body


@pytest.mark.django_db
def test_add_event_records_the_author(client, calendar, staff_user):
    client.force_login(staff_user)

    resp = post_add_event(client, calendar, one_off_data("Authored"))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert Event.objects.get(title="Authored").created_by == staff_user


@pytest.mark.django_db
def test_anonymous_add_under_a_permissive_policy_has_no_author(
    client,
    calendar,
    settings,
):
    settings.CALENDAR_POLICY = GRANT_ALL

    resp = post_add_event(client, calendar, one_off_data("Anonymous"))

    assert resp.status_code == HTTPStatus.NO_CONTENT
    assert Event.objects.get(title="Anonymous").created_by is None


@pytest.mark.django_db
def test_edit_passes_the_event_to_the_policy(
    client,
    calendar,
    staff_user,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = RECORDING
    RecordingPolicy.calls.clear()
    event = linked_event(event_factory, calendar, title="Original")
    client.force_login(staff_user)

    client.post(event_url("edit_event", calendar, event), data=one_off_data("Renamed"))

    assert (ACTION_EDIT_EVENT, event) in RecordingPolicy.calls


@pytest.mark.django_db
def test_delete_passes_the_event_to_the_policy(
    client,
    calendar,
    staff_user,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = RECORDING
    RecordingPolicy.calls.clear()
    event = linked_event(event_factory, calendar)
    client.force_login(staff_user)

    client.post(event_url("delete_event", calendar, event))

    assert (ACTION_DELETE_EVENT, event) in RecordingPolicy.calls
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_access.py -q`
Expected: failures in the private-grid, 403, summary, unpublished-marked, author and event-passing tests. `test_published_events_carry_no_status_mark` and `test_anonymous_add_under_a_permissive_policy_has_no_author` already pass: they guard Steps 3 and 5.

- [ ] **Step 3: Let the services take the statuses**

```bash
.venv/bin/python - <<'PY'
from pathlib import Path

path = Path("htmx_calendar/services.py")
text = path.read_text()
old_sig = "\n) -> dict:\n"
assert text.count(old_sig) == 4, text.count(old_sig)
text = text.replace(old_sig, "\n    statuses: set[str] | None = None,\n) -> dict:\n")
old_filter = "include_statuses={EventInCalendar.Status.PUBLISHED},"
assert text.count(old_filter) == 4, text.count(old_filter)
text = text.replace(
    old_filter,
    "include_statuses=(\n"
    "            set(statuses)\n"
    "            if statuses is not None\n"
    "            else {EventInCalendar.Status.PUBLISHED}\n"
    "        ),",
)
path.write_text(text)
print("ok")
PY
```

Expected: `ok`.

- [ ] **Step 4: Check `view` in the read views and pass events to the policy**

In `htmx_calendar/views.py`:

The permissions import block becomes:

```python
from .permissions import ACTION_ADD_EVENT
from .permissions import ACTION_DELETE_EVENT
from .permissions import ACTION_EDIT_EVENT
from .permissions import ACTION_PUBLISH_EVENT
from .permissions import ACTION_VIEW
from .permissions import calendar_permission_required
from .permissions import can
from .permissions import refuse
from .permissions import visible_statuses
```

Replace everything from `@require_GET` above `def daily_view` down to the end of `yearly_view` with:

```python
def _render_grid(request, calendar, mode, build_context, **date_kwargs):
    """Render one of the four grids with the statuses the user may see."""
    ctx = build_context(
        calendar,
        statuses=visible_statuses(request.user, calendar),
        **date_kwargs,
    )
    return render(request, get_template_for_mode(mode, request), ctx)


@calendar_permission_required(ACTION_VIEW)
@require_GET
def daily_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int | None = None,
    month: int | None = None,
    day: int | None = None,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Return the daily page view (grid) for the given date and calendar."""
    if year is None and month is None and day is None:
        target = timezone.localdate()
        year, month, day = target.year, target.month, target.day
    elif None in (year, month, day):
        msg = "Either year, month and day must all be provided, or none."
        raise Http404(msg)
    return _render_grid(
        request,
        calendar,
        "daily",
        get_daily_context,
        year=year,
        month=month,
        day=day,
    )


@calendar_permission_required(ACTION_VIEW)
@require_GET
def weekly_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int | None = None,
    week: int | None = None,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Return the weekly page view (grid) for the given week and calendar."""
    if year is None and week is None:
        iso = timezone.localdate().isocalendar()
        year, week = iso.year, iso.week
    elif None in (year, week):
        msg = "Either both year and week must be provided, or neither."
        raise Http404(msg)
    return _render_grid(request, calendar, "weekly", get_weekly_context, year=year, week=week)


@calendar_permission_required(ACTION_VIEW)
@require_GET
def monthly_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int | None = None,
    month: int | None = None,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Return the monthly page view (grid) for the given month and calendar."""
    if year is None and month is None:
        now = timezone.now()
        year, month = now.year, now.month
    elif None in (year, month):
        msg = "Either both year and month must be provided, or neither."
        raise Http404(msg)
    return _render_grid(
        request,
        calendar,
        "monthly",
        get_monthly_context,
        year=year,
        month=month,
    )


@calendar_permission_required(ACTION_VIEW)
@require_GET
def yearly_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    year: int | None = None,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Return the yearly page view (grid) for the given year and calendar."""
    if year is None:
        year = timezone.localdate().year
    return _render_grid(request, calendar, "yearly", get_yearly_context, year=year)
```

In `add_event_view`, the line `form.save(status=status)` becomes:

```python
            author = request.user if request.user.is_authenticated else None
            form.save(status=status, created_by=author)
```

Replace `edit_event_view` from its decorators to the end of its body with:

```python
@calendar_permission_required(ACTION_VIEW)
@require_http_methods(["GET", "POST"])
def edit_event_view(
    request: HttpRequest,
    calendar_slug: str,
    event_pk: int,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Edit an existing event linked to a calendar."""
    event = get_object_or_404(Event, pk=event_pk, site=request.site)
    # Verify the event belongs to this calendar.
    get_object_or_404(EventInCalendar, event=event, calendar=calendar)
    can_edit = can(request.user, ACTION_EDIT_EVENT, calendar, event)

    if request.method == "POST":
        if not can_edit:
            return HttpResponse(status=403)
        form = AddEventForm(
            request.POST,
            request.FILES,
            instance=event,
            calendar=calendar,
        )
        if form.is_valid():
            form.save()
            return HttpResponse(
                status=204,
                headers={
                    "HX-Trigger": json.dumps(
                        {
                            f"calendar:{calendar_slug}:changed": True,
                            "close-modal": True,
                        },
                    ),
                },
            )
    else:
        form = AddEventForm(instance=event, calendar=calendar)

    initial_recurrent = bool(
        event.recurrences and getattr(event.recurrences, "rrules", None),
    )

    return render(
        request,
        "htmx_calendar/modal_form.html",
        {
            "form": form,
            "calendar": calendar,
            "form_action_url": request.path,
            "modal_title": _("Edit event"),
            "initial_recurrent": "true" if initial_recurrent else "false",
            "initial_unavailability": "true" if event.unavailability else "false",
            "can_edit": can_edit,
            "event_pk": event.pk,
        },
    )
```

Replace `event_detail_view` from its decorator to the end of its body with:

```python
@calendar_permission_required(ACTION_VIEW)
@require_GET
def event_detail_view(
    request: HttpRequest,
    calendar_slug: str,  # noqa: ARG001
    event_pk: int,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Show a read-only summary of an event, for the modal.

    ``?start=<iso datetime>`` names the occurrence that was clicked, so a
    recurring event shows that occurrence's date rather than its first one.
    Events whose status the user may not see answer 404.
    """
    event = get_object_or_404(Event, pk=event_pk, site=request.site)
    membership = get_object_or_404(EventInCalendar, event=event, calendar=calendar)
    if membership.status not in visible_statuses(request.user, calendar):
        raise Http404

    start = _parse_occurrence_start(request.GET.get("start")) or event.dtstart
    end = start + timedelta(minutes=event.duration)

    return render(
        request,
        "htmx_calendar/event_detail.html",
        {
            "calendar": calendar,
            "event": event,
            "start": start,
            "end": end,
            "can_edit": can(request.user, ACTION_EDIT_EVENT, calendar, event),
        },
    )
```

Replace `delete_event_view` from its decorators to the end of its body with:

```python
@calendar_permission_required(ACTION_VIEW)
@require_POST
def delete_event_view(
    request: HttpRequest,
    calendar_slug: str,
    event_pk: int,
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Delete an event from a calendar, if the policy allows it for this event."""
    event = get_object_or_404(Event, pk=event_pk, site=request.site)
    get_object_or_404(EventInCalendar, event=event, calendar=calendar)
    if not can(request.user, ACTION_DELETE_EVENT, calendar, event):
        return refuse(request)
    event.delete()
    return HttpResponse(
        status=204,
        headers={
            "HX-Trigger": json.dumps(
                {
                    f"calendar:{calendar_slug}:changed": True,
                    "close-modal": True,
                },
            ),
        },
    )
```

Run: `grep -n "get_object_or_404(Calendar" htmx_calendar/views.py`
Expected: no output (the decorator resolves every calendar).

- [ ] **Step 5: Mark unpublished events in the grids**

```bash
.venv/bin/python - <<'PY'
from pathlib import Path

components = Path("htmx_calendar/templates/htmx_calendar/components")

events = components / "monthly_day_events.html"
text = events.read_text()
assert text.count("    <li>\n") == 1
events.write_text(text.replace(
    "    <li>\n",
    '    <li{% if e.status != "published" %} data-cal-status="{{ e.status }}"{% endif %}>\n',
))

for name in ["weekly_grid.html", "daily_grid.html"]:
    path = components / name
    lines = path.read_text().splitlines(keepends=True)
    out = []
    inserted = 0
    for line in lines:
        for var in ("ev", "seg"):
            if f"event_pk={var}.occ.event.pk" in line:
                indent = line[: len(line) - len(line.lstrip())]
                out.append(
                    f'{indent}{{% if {var}.occ.status != "published" %}}'
                    f'data-cal-status="{{{{ {var}.occ.status }}}}"{{% endif %}}\n',
                )
                inserted += 1
        out.append(line)
    assert inserted == 2, (name, inserted)
    path.write_text("".join(out))
print("ok")
PY
```

Expected: `ok`.

Append to `htmx_calendar/static/htmx_calendar/htmx_calendar.css`:

```css

/* Events that editors see before they are published. */
[data-cal-status] {
  opacity: 0.6;
  font-style: italic;
}
```

- [ ] **Step 6: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_access.py -q`
Expected: 23 passed.

Run: `make test`
Expected: both suites pass. If an existing test asserts that a logged-in staff user does *not* see an unpublished event in a grid, it encodes the behaviour spec decision 9 changes: make that test use an anonymous client, and record it as a ruling.

- [ ] **Step 7: Commit**

```bash
git add -A htmx_calendar tests
git commit -m "feat: enforce the policy in every view; editors see unpublished events marked"
```

---

### Task 5: Views offered and the calendar root

**Files:**
- Create: `htmx_calendar/templates/htmx_calendar/components/view_label.html`, `tests/core/test_views_offered.py`
- Modify: `htmx_calendar/views.py`, `htmx_calendar/urls.py`, `htmx_calendar/services.py`, `htmx_calendar/templates/htmx_calendar/components/mode_toggle.html`, `htmx_calendar/templates/htmx_calendar/components/header_section.html`

**Interfaces:**
- Consumes: `calendar_options(calendar) -> CalendarOptions` (Task 2); `_render_grid` (Task 4).
- Produces: context variable `cal_options` (a `CalendarOptions`) in every grid response; URL name `htmx_calendar:calendar` (`<calendar_slug>/`); template `htmx_calendar/components/view_label.html` (reads `mode`).

- [ ] **Step 1: Write the tests**

Create `tests/core/test_views_offered.py`:

```python
from http import HTTPStatus

import pytest
from django.urls import reverse

FRAGMENT = {"HTTP_HX_REQUEST": "true"}


def _url(calendar, mode):
    return reverse(f"htmx_calendar:{mode}", kwargs={"calendar_slug": calendar.slug})


def _root(calendar):
    return reverse("htmx_calendar:calendar", kwargs={"calendar_slug": calendar.slug})


@pytest.fixture
def month_and_day(calendar):
    calendar.views = ["monthly", "daily"]
    calendar.default_view = "daily"
    calendar.save()
    return calendar


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "daily"])
def test_offered_views_answer(client, month_and_day, mode):
    assert client.get(_url(month_and_day, mode)).status_code == HTTPStatus.OK


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["weekly", "yearly"])
def test_views_not_offered_answer_404(client, month_and_day, mode):
    assert client.get(_url(month_and_day, mode)).status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_switcher_lists_only_offered_views(client, month_and_day):
    body = client.get(_url(month_and_day, "monthly"), **FRAGMENT).content.decode()

    assert "Month view" in body
    assert "Day view" in body
    assert "Week view" not in body
    assert "Year view" not in body


@pytest.mark.django_db
def test_single_view_has_no_switcher_for_visitors(client, calendar):
    calendar.views = ["monthly"]
    calendar.save()

    body = client.get(_url(calendar, "monthly"), **FRAGMENT).content.decode()

    assert "data-cal-dropdown" not in body


@pytest.mark.django_db
def test_single_view_keeps_the_add_menu_for_editors(client, calendar, staff_user):
    calendar.views = ["monthly"]
    calendar.save()
    client.force_login(staff_user)

    body = client.get(_url(calendar, "monthly"), **FRAGMENT).content.decode()

    assert "Create event" in body
    assert "Month view" not in body


@pytest.mark.django_db
def test_calendar_root_redirects_to_the_default_view(client, month_and_day):
    resp = client.get(_root(month_and_day))

    assert resp.status_code == HTTPStatus.FOUND
    assert resp["Location"] == _url(month_and_day, "daily")


@pytest.mark.django_db
def test_calendar_root_defaults_to_the_month(client, calendar):
    assert client.get(_root(calendar))["Location"] == _url(calendar, "monthly")
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_views_offered.py -q`
Expected: failures in every test except the two `test_offered_views_answer` cases, which already pass and guard Step 3. The root tests fail with `NoReverseMatch`.

- [ ] **Step 3: Resolve the options in the views and add the root**

In `htmx_calendar/views.py`, add the imports:

```python
from django.shortcuts import redirect

from .options import calendar_options
```

Replace `_render_grid` with:

```python
def _render_grid(request, calendar, mode, build_context, **date_kwargs):
    """Render one of the four grids, if the calendar offers it."""
    options = calendar_options(calendar)
    if mode not in options.views:
        raise Http404
    ctx = build_context(
        calendar,
        statuses=visible_statuses(request.user, calendar),
        **date_kwargs,
    )
    ctx["cal_options"] = options
    return render(request, get_template_for_mode(mode, request), ctx)
```

and add, after `yearly_view`:

```python
@calendar_permission_required(ACTION_VIEW)
@require_GET
def calendar_root(
    request: HttpRequest,  # noqa: ARG001
    calendar_slug: str,  # noqa: ARG001
    *,
    calendar: Calendar,
) -> HttpResponse:
    """Redirect to the calendar's default view."""
    view = calendar_options(calendar).default_view
    return redirect(f"htmx_calendar:{view}", calendar_slug=calendar.slug)
```

In `htmx_calendar/urls.py`, add as the first entry of `urlpatterns`:

```python
    path(
        "<slug:calendar_slug>/",
        views.calendar_root,
        name="calendar",
    ),
```

In `htmx_calendar/services.py`, delete the four lines `"all_modes": ["daily", "weekly", "monthly", "yearly"],`; the switchers read `cal_options.views` instead.

Run: `grep -rn "all_modes" htmx_calendar tests`
Expected: only `htmx_calendar/templates/htmx_calendar/components/mode_toggle.html`, which Step 4 changes. If a test asserts `all_modes`, change it to assert `resp.context["cal_options"].views`.

- [ ] **Step 4: Make the switchers list the offered views**

Create `htmx_calendar/templates/htmx_calendar/components/view_label.html`:

```django
{% load i18n %}{# Context: mode (monthly, weekly, daily or yearly) #}{% if mode == "daily" %}{% trans "Day view" %}{% elif mode == "weekly" %}{% trans "Week view" %}{% elif mode == "monthly" %}{% trans "Month view" %}{% elif mode == "yearly" %}{% trans "Year view" %}{% endif %}
```

Update `mode_toggle.html`:

```bash
.venv/bin/python - <<'PY'
import re
from pathlib import Path

path = Path("htmx_calendar/templates/htmx_calendar/components/mode_toggle.html")
text = path.read_text()
chain = re.compile(r'\{% if mode == "daily" %\}.*?\{% endif %\}', re.DOTALL)
text, count = chain.subn('{% include "htmx_calendar/components/view_label.html" %}', text)
assert count == 2, count
assert text.count("{% for mode in all_modes %}") == 1
text = text.replace("{% for mode in all_modes %}", "{% for mode in cal_options.views %}")
path.write_text(text)
print("ok")
PY
```

Expected: `ok`.

Replace `htmx_calendar/templates/htmx_calendar/components/header_section.html` with:

```django
{% load i18n cal_tags %}

{% calendar_can calendar "add_event" as can_add %}
<header class="flex flex-none items-center justify-between border-b border-gray-200 px-6 py-4">
  {% include "htmx_calendar/components/calendar_label.html" with mode=view_mode %}
  <div class="flex items-center">
    <div class="relative flex items-center rounded-md bg-white shadow-xs outline -outline-offset-1 outline-gray-300 md:items-stretch">
      {% include "htmx_calendar/components/prev.html" with mode=view_mode %}
      {% include "htmx_calendar/components/today.html" with mode=view_mode %}
      <span class="relative -mx-px h-5 w-px bg-gray-300 md:hidden"></span>
      {% include "htmx_calendar/components/next.html" with mode=view_mode %}
    </div>
    <div class="hidden md:ml-4 md:flex md:items-center">
      {% if cal_options.views|length > 1 %}
        {% include "htmx_calendar/components/mode_toggle.html" with mode=view_mode %}
      {% endif %}
      {% if can_add %}
        <div class="ml-6 h-6 w-px bg-gray-300"></div>
        <button type="button"
                hx-get="{% url 'htmx_calendar:add_event' calendar_slug=calendar.slug %}"
                hx-target="#dialog"
                hx-swap="innerHTML"
                onclick="window.dispatchEvent(new CustomEvent('open-modal'))"
                class="ml-6 rounded-md bg-accent px-3 py-2 text-sm font-semibold text-white shadow-xs hover:bg-accent/80">
          {% trans "Add event" %}
        </button>
      {% endif %}
    </div>
    {% if can_add or cal_options.views|length > 1 %}
      <div class="ml-6 md:hidden relative" data-cal-dropdown-container>
        <button type="button"
                class="relative flex items-center rounded-full text-gray-400 outline-offset-8 hover:text-gray-500"
                data-cal-dropdown
                aria-expanded="false"
                aria-haspopup="menu">
          <span class="absolute -inset-2"></span>
          <span class="sr-only">{% trans "Open menu" %}</span>
          <svg viewBox="0 0 20 20"
               fill="currentColor"
               aria-hidden="true"
               class="size-5">
            <path d="M3 10a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0ZM8.5 10a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0ZM15.5 8.5a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3Z" />
          </svg>
        </button>
        <div data-cal-dropdown-menu
             class="absolute right-0 z-50 mt-3 w-44 origin-top-right divide-y divide-gray-100 overflow-hidden rounded-md bg-white shadow-lg outline-1 outline-black/5"
             role="menu"
             aria-orientation="vertical">
          {% if can_add %}
            <div class="py-1">
              <button role="menuitem"
                      type="button"
                      hx-get="{% url 'htmx_calendar:add_event' calendar_slug=calendar.slug %}"
                      hx-target="#dialog"
                      hx-swap="innerHTML"
                      class="block w-full px-4 py-2 text-left text-sm text-gray-700 hover:bg-gray-100 hover:text-gray-900 focus:bg-gray-100 focus:text-gray-900 focus:outline-hidden"
                      onclick="window.dispatchEvent(new CustomEvent('open-modal'))">
                {% trans "Create event" %}
              </button>
            </div>
          {% endif %}
          {% if cal_options.views|length > 1 %}
            <div class="py-1">
              {% for mode in cal_options.views %}
                {% with endpoint_root='htmx_calendar:'|add:mode %}
                  <button role="menuitem"
                          hx-get="{% url endpoint_root calendar_slug=calendar.slug %}"
                          hx-target="#{{ calendar.slug }}-{{ view_mode }}-grid"
                          hx-swap="outerHTML"
                          class="block px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 hover:text-gray-900 focus:bg-gray-100 focus:text-gray-900 focus:outline-hidden">{% include "htmx_calendar/components/view_label.html" %}</button>
                {% endwith %}
              {% endfor %}
            </div>
          {% endif %}
        </div>
      </div>
    {% endif %}
  </div>
</header>
```

- [ ] **Step 5: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_views_offered.py -q`
Expected: 9 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 6: Commit**

```bash
git add -A htmx_calendar tests
git commit -m "feat: calendars offer a subset of views; the calendar root redirects to the default"
```

---

### Task 6: Startup checks for the settings

**Files:**
- Create: `htmx_calendar/checks.py`, `tests/core/test_checks.py`
- Modify: `htmx_calendar/apps.py`

**Interfaces:**
- Consumes: `OPTION_NAMES`, `is_valid_option`, `import_from_setting` (Task 2); `CalendarPolicy` (Task 3).
- Produces: `htmx_calendar.checks.check_calendar_settings(app_configs=None, **kwargs) -> list[CheckMessage]`, registered with Django's check framework. Ids: `htmx_calendar.E001` (policy), `E002` (rules), `E003` (defaults), `W001` (leftover `CALENDRIER_*` settings).

- [ ] **Step 1: Write the tests**

Create `tests/core/test_checks.py`:

```python
from django.core import checks

from htmx_calendar.checks import check_calendar_settings


def _ids(messages):
    return [message.id for message in messages]


def test_no_calendar_settings_give_no_messages():
    assert check_calendar_settings() == []


def test_policy_that_cannot_be_imported(settings):
    settings.CALENDAR_POLICY = "htmx_calendar.nowhere.Policy"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E001"]


def test_policy_that_is_not_a_policy(settings):
    settings.CALENDAR_POLICY = "htmx_calendar.options.CalendarOptions"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E001"]


def test_valid_policy(settings):
    settings.CALENDAR_POLICY = "tests.core.policies.GrantAllPolicy"

    assert check_calendar_settings() == []


def test_rules_that_cannot_be_imported(settings):
    settings.CALENDAR_RULES = "htmx_calendar.nowhere.rules"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E002"]


def test_rules_that_are_not_callable(settings):
    settings.CALENDAR_RULES = "htmx_calendar.options.VIEW_NAMES"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E002"]


def test_valid_rules(settings):
    settings.CALENDAR_RULES = "tests.core.test_options.month_and_day_rule"

    assert check_calendar_settings() == []


def test_unknown_default_option(settings):
    settings.CALENDAR_DEFAULTS = {"colour": "red"}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E003"]


def test_invalid_default_value(settings):
    settings.CALENDAR_DEFAULTS = {"views": ["hourly"]}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E003"]


def test_valid_defaults(settings):
    settings.CALENDAR_DEFAULTS = {"views": ["monthly"], "default_view": "monthly"}

    assert check_calendar_settings() == []


def test_leftover_calendrier_setting_warns(settings):
    settings.CALENDRIER_BASE_TEMPLATE = "base.html"

    assert _ids(check_calendar_settings()) == ["htmx_calendar.W001"]


def test_checks_are_registered_with_django(settings):
    settings.CALENDAR_DEFAULTS = {"views": ["hourly"]}

    assert "htmx_calendar.E003" in _ids(checks.run_checks())
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_checks.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'htmx_calendar.checks'`.

- [ ] **Step 3: Write `htmx_calendar/checks.py`**

```python
"""System checks for the CALENDAR_* settings."""

from django.conf import settings
from django.core.checks import Error
from django.core.checks import Warning  # noqa: A004
from django.core.checks import register

from .options import OPTION_NAMES
from .options import import_from_setting
from .options import is_valid_option
from .policy import CalendarPolicy

IMPORT_ERRORS = (ImportError, AttributeError, ValueError)


def _check_policy():
    path = getattr(settings, "CALENDAR_POLICY", None)
    if not path:
        return []
    try:
        policy = import_from_setting(path)
    except IMPORT_ERRORS as exc:
        return [Error(f"CALENDAR_POLICY {path!r} cannot be imported: {exc}", id="htmx_calendar.E001")]
    if not (isinstance(policy, type) and issubclass(policy, CalendarPolicy)):
        return [Error(f"CALENDAR_POLICY {path!r} is not a CalendarPolicy subclass.", id="htmx_calendar.E001")]
    return []


def _check_rules():
    path = getattr(settings, "CALENDAR_RULES", None)
    if not path:
        return []
    try:
        rules = import_from_setting(path)
    except IMPORT_ERRORS as exc:
        return [Error(f"CALENDAR_RULES {path!r} cannot be imported: {exc}", id="htmx_calendar.E002")]
    if not callable(rules):
        return [Error(f"CALENDAR_RULES {path!r} is not callable.", id="htmx_calendar.E002")]
    return []


def _check_defaults():
    errors = []
    for name, value in getattr(settings, "CALENDAR_DEFAULTS", {}).items():
        if name not in OPTION_NAMES:
            errors.append(Error(f"CALENDAR_DEFAULTS has an unknown option {name!r}.", id="htmx_calendar.E003"))
        elif not is_valid_option(name, value):
            errors.append(Error(f"CALENDAR_DEFAULTS[{name!r}] = {value!r} is not valid.", id="htmx_calendar.E003"))
    return errors


def _check_leftovers():
    leftovers = sorted(name for name in dir(settings) if name.startswith("CALENDRIER_"))
    if not leftovers:
        return []
    return [
        Warning(
            f"{', '.join(leftovers)} {'is' if len(leftovers) == 1 else 'are'} no longer read.",
            hint="See the CHANGELOG for the CALENDAR_ settings that replace them.",
            id="htmx_calendar.W001",
        ),
    ]


@register()
def check_calendar_settings(app_configs=None, **kwargs):  # noqa: ARG001
    return [*_check_policy(), *_check_rules(), *_check_defaults(), *_check_leftovers()]
```

Format the file with the project's line length (88) before committing; the long lines above are wrapped by `ruff format` or by hand.

- [ ] **Step 4: Register the checks when the app is ready**

Replace `htmx_calendar/apps.py` with:

```python
from django.apps import AppConfig


class HtmxCalendarConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "htmx_calendar"
    verbose_name = "HTMX Calendar"

    def ready(self):
        # Importing the module registers the system checks. It waits for
        # ready() because the checks import models, which the app registry
        # must have loaded first.
        from . import checks  # noqa: F401, PLC0415
```

- [ ] **Step 5: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_checks.py -q`
Expected: 12 passed.

Run: `.venv/bin/python manage.py check --settings=sandbox.plain.settings`
Expected: `System check identified no issues (0 silenced).`

Run: `make test`
Expected: both suites pass.

- [ ] **Step 6: Commit**

```bash
git add htmx_calendar/checks.py htmx_calendar/apps.py tests/core/test_checks.py
git commit -m "feat: startup checks for the CALENDAR_ settings"
```

---

### Task 7: Editing the options in the Django admin and Wagtail

**Files:**
- Modify: `htmx_calendar/wagtail_hooks.py`
- Create: `tests/core/test_admin.py`
- Modify: `tests/integration/wagtail/test_wagtail.py`

**Interfaces:**
- Consumes: the four `Calendar` fields (Task 2).
- Produces: `CalendarSnippetViewSet.panels` listing `name`, `slug`, `site`, `views`, `default_view`, `template_set`, `label_providers`.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_admin.py`. The Django admin needs no code: these tests pin that Task 2's fields appear there with runtime choices, and pass as soon as they are written.

```python
import pytest
from django import forms
from django.contrib import admin

from htmx_calendar.admin import CalendarAdmin
from htmx_calendar.models import Calendar


@pytest.fixture
def form_class(rf, settings):
    settings.CALENDAR_TEMPLATE_SETS = {"renaud": "Renaud"}
    return CalendarAdmin(Calendar, admin.site).get_form(rf.get("/"))


def test_admin_offers_the_registered_template_sets(form_class):
    choices = list(form_class.base_fields["template_set"].choices)

    assert ("renaud", "Renaud") in choices


def test_admin_edits_views_as_checkboxes(form_class):
    field = form_class.base_fields["views"]

    assert isinstance(field.widget, forms.CheckboxSelectMultiple)
    assert [value for value, _label in field.choices] == [
        "monthly",
        "weekly",
        "daily",
        "yearly",
    ]


def test_admin_edits_label_sources_as_checkboxes(form_class):
    field = form_class.base_fields["label_providers"]

    assert isinstance(field.widget, forms.CheckboxSelectMultiple)
    assert "categories" in [value for value, _label in field.choices]


@pytest.mark.django_db
def test_admin_form_saves_the_options(form_class, site):
    form = form_class(
        data={
            "site": site.pk,
            "name": "Agenda",
            "slug": "agenda",
            "template_set": "renaud",
            "label_providers": ["categories"],
            "views": ["monthly", "daily"],
            "default_view": "daily",
        },
    )
    assert form.is_valid(), form.errors

    calendar = form.save()
    calendar.refresh_from_db()

    assert calendar.template_set == "renaud"
    assert calendar.views == ["monthly", "daily"]
    assert calendar.default_view == "daily"
```

Append to `tests/integration/wagtail/test_wagtail.py`, adding `from django import forms` and `from wagtail.admin.panels import ObjectList` to its imports:

```python
def test_snippet_form_offers_the_calendar_options(settings):
    settings.CALENDAR_TEMPLATE_SETS = {"renaud": "Renaud"}

    edit_handler = ObjectList(CalendarSnippetViewSet.panels).bind_to_model(Calendar)
    fields = edit_handler.get_form_class().base_fields

    assert ("renaud", "Renaud") in list(fields["template_set"].choices)
    assert isinstance(fields["views"].widget, forms.CheckboxSelectMultiple)
    assert isinstance(fields["label_providers"].widget, forms.CheckboxSelectMultiple)
    assert "default_view" in fields
```

- [ ] **Step 2: Run them**

Run: `.venv/bin/python -m pytest tests/core/test_admin.py -q`
Expected: 4 passed.

Run: `make test-wagtail`
Expected: `test_snippet_form_offers_the_calendar_options` fails with `AttributeError: type object 'CalendarSnippetViewSet' has no attribute 'panels'`.

- [ ] **Step 3: Give the snippet its panels**

In `htmx_calendar/wagtail_hooks.py`, inside the `try:` block, add the import:

```python
    from wagtail.admin.panels import FieldPanel
```

and in `class CalendarSnippetViewSet`, after `model = Calendar`:

```python
        panels = [
            FieldPanel("name"),
            FieldPanel("slug"),
            FieldPanel("site"),
            FieldPanel("views"),
            FieldPanel("default_view"),
            FieldPanel("template_set"),
            FieldPanel("label_providers"),
        ]
```

- [ ] **Step 4: Run the tests**

Run: `make test-wagtail`
Expected: 3 passed.

Run: `.venv/bin/python -m tox -e py312-dj52-wagtail70,py314-dj60-wagtail80`
Expected: both `OK`. (Panels and `bind_to_model` must work on the oldest and newest Wagtail.)

- [ ] **Step 5: Commit**

```bash
git add htmx_calendar/wagtail_hooks.py tests/core/test_admin.py tests/integration/wagtail/test_wagtail.py
git commit -m "feat: edit calendar options in the Django admin and the Wagtail snippet"
```

---

### Task 8: Docs and the final checks

**Files:**
- Modify: `README.md`, `CHANGELOG.md`

**Interfaces:**
- Consumes: everything above.

- [ ] **Step 1: Update the README**

```bash
.venv/bin/python - <<'PY'
from pathlib import Path

path = Path("README.md")
text = path.read_text()
for old, new in [
    ('"htmx_calendar.context_processors.calendrier",', '"htmx_calendar.context_processors.calendar",'),
    ('CALENDRIER_BASE_TEMPLATE = "myapp/base.html"', 'CALENDAR_BASE_TEMPLATE = "myapp/base.html"'),
]:
    assert text.count(old) == 1, old
    text = text.replace(old, new)
for old, new in [
    ("## 7. django CMS", "## 8. django CMS"),
    ("## 8. Wagtail integration", "## 9. Wagtail integration"),
    ("## 9. Development", "## 10. Development"),
    ("## 10. Settings reference", "## 11. Settings reference"),
]:
    assert text.count(old) == 1, old
    text = text.replace(old, new)
path.write_text(text)
print("ok")
PY
```

Expected: `ok`.

Then, in `README.md`, replace the whole of section 5 (from `## 5. Permission configuration` up to the line before `## 6.`) with:

````markdown
## 5. Permissions

A policy decides who may view a calendar and who may add, edit, delete and
publish its events. The default lets everyone view and active staff do
everything else; staff also see unpublished events in the grids, marked.

Choose another policy in settings:

```python
CALENDAR_POLICY = "htmx_calendar.policy.ModelPermissionsPolicy"
```

`ModelPermissionsPolicy` follows Django's permissions on events (add, change,
delete, and "Can publish events"), which Wagtail's group permissions screen
can grant.

To write your own, subclass `CalendarPolicy`:

```python
from htmx_calendar.permissions import ACTION_EDIT_EVENT, ACTION_VIEW
from htmx_calendar.policy import CalendarPolicy


class AuthorsEditTheirOwn(CalendarPolicy):
    def can(self, user, action, calendar, event=None):
        if action == ACTION_VIEW:
            return True
        if action == ACTION_EDIT_EVENT and event is not None:
            return user.is_authenticated and event.created_by_id == user.pk
        return user.is_active and user.is_staff
```

`event` is passed for actions on an existing event. `visible_statuses(user,
calendar)` decides which events a user sees: by default, users who may edit
see every status and others see published events only.

Actions (import from `htmx_calendar.permissions`): `ACTION_VIEW`,
`ACTION_ADD_EVENT`, `ACTION_EDIT_EVENT`, `ACTION_DELETE_EVENT`,
`ACTION_PUBLISH_EVENT`, `ACTION_APPROVE_EVENT`.

In templates:

```django
{% load cal_tags %}
{% calendar_can calendar "add_event" as can_add %}
{% calendar_can calendar "edit_event" event=event as can_edit %}
```

A visitor refused `view` is sent to the login page; a logged-in user gets
403.

````

Directly before `## 8. django CMS`, add:

````markdown
## 7. Options per calendar

Each calendar has four options. Editors set them on the calendar in the
Django admin or the Wagtail snippet; a project can set them in code. For each
option the first value found wins:

1. the embed (a template tag or block that renders the calendar),
2. the calendar's own field, when not blank,
3. `CALENDAR_RULES`, a function `(calendar) -> dict` in your code,
4. `CALENDAR_DEFAULTS`, a dict in settings,
5. the package default.

| Option | Meaning | Package default |
|---|---|---|
| `views` | Views offered: `monthly`, `weekly`, `daily`, `yearly` | all four |
| `default_view` | Where `/cal/<calendar slug>/` leads | `monthly` |
| `template_set` | A registered template set (used from a later release) | none |
| `label_providers` | Label sources (used from a later release) | `categories` |

The view switcher lists only the offered views and disappears when there is
one; other views answer 404.

A project without editors can use code only:

```python
# settings.py
CALENDAR_DEFAULTS = {"views": ["monthly", "daily"]}
CALENDAR_RULES = "myproject.calendar.rules"
```

```python
# myproject/calendar.py
def rules(calendar):
    if calendar.site.domain == "festival.example":
        return {"default_view": "daily"}
    return {}
```

````

Replace the table of section 11 (`## 11. Settings reference`) with:

```markdown
| Setting | Type | Default | Description |
|---|---|---|---|
| `CALENDAR_BASE_TEMPLATE` | template name | `"base.html"` | Template that `htmx_calendar/base.html` extends |
| `CALENDAR_POLICY` | dotted path | `htmx_calendar.policy.DefaultPolicy` | The permission policy class |
| `CALENDAR_DEFAULTS` | dict | `{}` | Project defaults for the options of section 7 |
| `CALENDAR_RULES` | dotted path | `None` | Function `(calendar) -> dict` of options |
| `CALENDAR_TEMPLATE_SETS` | dict | `{}` | Registered template sets, name → label |
| `CALENDAR_LABEL_PROVIDERS` | dict | `{}` | Registered label providers, name → class path |
```

Run: `grep -n -i "calendrier" README.md`
Expected: only the line of the "Upgrading from `calendrier` (0.1.x)" subsection and its instructions about the old app name.

- [ ] **Step 2: Add the CHANGELOG entry**

Directly above `## [0.4.0] — unreleased`, add:

````markdown
## [Unreleased]

### Breaking

- **Settings use the prefix `CALENDAR_`.** `CALENDRIER_BASE_TEMPLATE` is now
  `CALENDAR_BASE_TEMPLATE`. A startup warning lists any `CALENDRIER_*`
  setting still present.
- **The context processor is `htmx_calendar.context_processors.calendar`**,
  and its variable `calendar_base_template`.
- **Template blocks** `calendrier_extra_head`, `calendrier_content` and
  `calendrier_dialog_content` are now `calendar_extra_head`,
  `calendar_content` and `calendar_dialog_content`.
- **`CALENDRIER_PERMISSION_CHECK` is replaced by `CALENDAR_POLICY`**, a policy
  class. `check_permission` and `default_permission_check` are gone; call
  `htmx_calendar.permissions.can(user, action, calendar, event=None)`.
- **Every view checks `view`.** With the default policy nothing changes for
  visitors.
- **Staff see unpublished events in the grids**, marked with
  `data-cal-status`.
- The unused `.calendrier-root` CSS variables are removed.

### Added

- Per-calendar options (`views`, `default_view`, and `template_set` and
  `label_providers` for later releases), resolved through the embed, the
  calendar's field, `CALENDAR_RULES`, `CALENDAR_DEFAULTS` and the package
  defaults. Editable in the Django admin and the Wagtail snippet.
- A calendar can offer a subset of views; `<calendar slug>/` redirects to its
  default view.
- `DefaultPolicy` and `ModelPermissionsPolicy`, and a "Can publish events"
  permission.
- `Event.created_by`, recorded when an event is added through the form.
- `{% calendar_can %}` takes an optional `event`.
- System checks for the `CALENDAR_*` settings.

### Upgrading (multi_site)

1. Rename the settings, the context processor and the template blocks above.
2. Turn `calendrier_permission_check` into a policy, and set
   `CALENDAR_POLICY` to its path:

   ```python
   from htmx_calendar.permissions import ACTION_VIEW
   from htmx_calendar.policy import CalendarPolicy


   class SiteEditorsPolicy(CalendarPolicy):
       def can(self, user, action, calendar, event=None):
           if action == ACTION_VIEW:
               return True
           return user_can_edit_site(user, calendar.site)
   ```

3. To offer month and day only on renaud, set the calendar's views in the
   Wagtail snippet, or return `{"views": ["monthly", "daily"]}` for renaud's
   site from `CALENDAR_RULES`.
4. Run `migrate`.

````

- [ ] **Step 3: Final checks**

Run: `grep -rn -i "calendrier" htmx_calendar tests sandbox --include="*.py" --include="*.html" --include="*.css" --include="*.js" | grep -v "/migrations/"`
Expected: no output.

Run: `.venv/bin/python manage.py makemigrations htmx_calendar --check --dry-run --settings=sandbox.plain.settings`
Expected: `No changes detected in app 'htmx_calendar'`.

Run: `make test`
Expected: both suites pass.

Run: `make test-matrix`
Expected: six environments `OK`.

Run: `make migrate`
Expected: migrations 0012 and 0013 apply in both sandboxes.

Run: `make check-sandbox`
Expected: `Sandbox OK` twice.

- [ ] **Step 4: Commit**

```bash
git add README.md CHANGELOG.md
git commit -m "docs: policy, per-calendar options and renamed settings"
```

---

## Noticed while planning, not in this plan

- `monthly_view` and `get_monthly_context` take the default month from `timezone.now()` (UTC) rather than the local date. Just after midnight on the 1st, a Paris visitor sees the previous month. It belongs with the bug list the owner is reviewing.
- In this part, `template_set` and `label_providers` are stored and resolved but nothing reads them yet; parts 2 and 3 do.
- `label_providers` keeps the registry's order rather than an order editors choose. The spec says "ordered list"; with checkboxes, the order of `CALENDAR_LABEL_PROVIDERS` is the priority. Part 3 should confirm or change that.
