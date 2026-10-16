# Extension points, part 2: template sets and `{% render_calendar %}` — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a site or a calendar replace any package template, and only the ones it changes, through named template sets; and let any template embed a calendar inline with `{% render_calendar %}`.

**Architecture:** `htmx_calendar/templating.py` maps a template's short name to the paths to try (the set's file, then the package's). `{% cal_include %}` replaces every `{% include %}` of a package template and resolves through the set in `cal_options`. `htmx_calendar/rendering.py` builds the grid context for views and for the new tag, including `cal_embed_vals`, the `hx-vals` JSON that makes HTMX requests from inside an embed repeat its set.

**Tech Stack:** Django 5.2–6.1 templates, htmx 2 (`hx-vals` inheritance), pytest-django, tox.

**Spec:** `docs/superpowers/specs/2026-10-15-extension-points-design.md`, section 4.2 (part 2 of section 8). Part 1 (merged on `main`) provides `calendar_options(calendar, embed=None)`, `registered_template_sets()`, the policy (`can`, `visible_statuses`) and the views offered.

## Global Constraints

- Short names are file names without extension. Components live at `htmx_calendar/components/<name>.html`; `base`, `daily_calendar`, `weekly_calendar`, `monthly_calendar`, `yearly_calendar`, `event_detail`, `modal_form` and `cms_monthly_calendar` at `htmx_calendar/<name>.html`.
- A set is a directory `htmx_calendar/sets/<set>/` holding `<name>.html` files; any template a set lacks falls back to the package's.
- Precedence for the set (spec 4.1): embed, then the calendar's field, then `CALENDAR_RULES`, then `CALENDAR_DEFAULTS`, then the package default. The embed is `{% render_calendar … set=… %}` or a request's `set` parameter.
- A request's `set` parameter is accepted only if registered in `CALENDAR_TEMPLATE_SETS`; otherwise it is ignored without error.
- **How navigation keeps the set (the plan's reading of spec 4.2):** every request a grid sends (previous, next, today, the view switcher, the refresh trigger, an event link, "Add event") is an `hx-get` on an element inside the grid's root `<div>`; there are no plain links. So instead of adding `set=<name>` to each of those URLs, the grid root carries `hx-vals='{"set": "<name>"}'`, which htmx adds to every request sent from inside it. The event summary (`<article>`) and the form (`<form>`) load into the modal, outside the grid, so they carry the same attribute. It is present only when the set came from the embed.
- Page templates extend `cal_base|default:"htmx_calendar/base.html"`, so rendering one without `cal_base` still works.
- `{% render_calendar %}` renders nothing when the user may not view the calendar, when the view is not offered, or without `request` in the context.
- The frozen django CMS files are not changed (`cms_monthly_calendar.html` keeps its plain `{% include %}`).
- The JavaScript hooks of the event form are unchanged.
- Test conventions from `CLAUDE.md`: pytest-django fixtures, no `override_settings`, imports at module top level, two blank lines between top-level definitions.

## Review Focus

1. **A request with an unregistered or malicious `set` parameter.** It must be ignored (package or calendar templates), with no error and no `hx-vals` echoing it. Test: Task 2, `test_unregistered_set_parameter_is_ignored`.
2. **Navigating inside an embedded calendar** (prev, next, the view switcher, opening an event, saving the form). Every HTMX request from inside the fragment, and from the summary and form it opens, must keep the embed's set. Tests: Task 2, `test_set_parameter_selects_a_registered_set_and_is_repeated`, `test_event_summary_repeats_the_embedded_set`, `test_form_repeats_the_embedded_set`.
3. **A calendar whose set lacks a template.** That template falls back to the package's. Test: Task 1, `test_cal_include_falls_back_when_the_set_lacks_the_template`.
4. **`{% render_calendar %}` on a page rendered without `request` in the context, or asked for a view that does not exist.** It renders nothing instead of crashing. Tests: Task 4, `test_renders_nothing_without_a_request`, `test_renders_nothing_for_an_unknown_view`.
5. **A set file that extends a package template and replaces one block inside a loop** (the event line). The replacement renders for each event. Test: Task 3.

## Execution notes for this machine

- Run shell commands one at a time; stop at the first failure and report it.
- A shell hook rewrites commands through `rtk`; if pytest output looks wrong, rerun as `rtk proxy .venv/bin/python -m pytest <args>`.
- `grep` checks whose expected result is "no output" exit with status 1; that is the passing result.
- `.venv` is Python 3.11 until the owner recreates it: `make test` (core and Wagtail suites) works on it; the six tox environments cover the declared range (`make test-matrix`, at least 10 minutes' timeout, output redirected to a file).
- `manage.py` commands use `--settings=sandbox.plain.settings`.

## File structure

| Path | Responsibility |
|---|---|
| `htmx_calendar/templating.py` (new) | Short names → paths to try |
| `htmx_calendar/rendering.py` (new) | `embed_from_request`, `embed_context`, `grid_context` |
| `htmx_calendar/templatetags/cal_tags.py` | Gains `cal_include` and `render_calendar` |
| `htmx_calendar/views.py` | Renders through `template_names`; pages get `cal_base` |
| package templates | `{% cal_include %}`; `hx-vals` on fragment roots; named blocks |
| `tests/templates/htmx_calendar/sets/{labelset,testset,blockset}/` (new) | Test sets |
| `tests/core/test_templating.py`, `test_template_sets.py`, `test_render_calendar.py` (new) | Tests |

---

### Task 1: Short names and `{% cal_include %}`

**Files:**
- Create: `htmx_calendar/templating.py`, `tests/core/test_templating.py`, `tests/templates/htmx_calendar/sets/labelset/view_label.html`
- Modify: `htmx_calendar/templatetags/cal_tags.py`

**Interfaces:**
- Produces: `templating.PAGE_TEMPLATES` (frozenset), `templating.template_path(name) -> str`, `templating.template_names(name, template_set="") -> list[str]`; tag `{% cal_include "<name>" key=value … %}`, which reads `cal_options.template_set` from the context (absent → package templates) and remembers each `(set, name)` choice in the render context for the rest of the render.

- [ ] **Step 1: Write the tests**

Create `tests/templates/htmx_calendar/sets/labelset/view_label.html` with exactly this content:

```django
Set view {{ mode }}
```

Create `tests/core/test_templating.py`:

```python
from unittest import mock

from django.template import Context
from django.template import Template
from django.template.loader import select_template

from htmx_calendar.options import CalendarOptions
from htmx_calendar.templating import template_names
from htmx_calendar.templating import template_path


def _options(template_set=""):
    return CalendarOptions(
        template_set=template_set,
        label_providers=("categories",),
        views=("monthly",),
        default_view="monthly",
    )


def _render(source, **context):
    return Template("{% load cal_tags %}" + source).render(Context(context)).strip()


def test_component_path():
    assert template_path("monthly_day") == "htmx_calendar/components/monthly_day.html"


def test_page_path():
    assert template_path("event_detail") == "htmx_calendar/event_detail.html"


def test_names_without_a_set():
    assert template_names("monthly_day") == [
        "htmx_calendar/components/monthly_day.html",
    ]


def test_names_with_a_set():
    assert template_names("monthly_day", "renaud") == [
        "htmx_calendar/sets/renaud/monthly_day.html",
        "htmx_calendar/components/monthly_day.html",
    ]


def test_cal_include_uses_the_package_template():
    html = _render('{% cal_include "view_label" mode="weekly" %}', cal_options=_options())

    assert html == "Week view"


def test_cal_include_prefers_the_set_template():
    html = _render(
        '{% cal_include "view_label" mode="weekly" %}',
        cal_options=_options("labelset"),
    )

    assert html == "Set view weekly"


def test_cal_include_falls_back_when_the_set_lacks_the_template():
    html = _render(
        '{% cal_include "view_label" mode="daily" %}',
        cal_options=_options("emptyset"),
    )

    assert html == "Day view"


def test_cal_include_without_options_uses_the_package_template():
    assert _render('{% cal_include "view_label" mode="monthly" %}') == "Month view"


def test_cal_include_arguments_do_not_leak_into_the_caller():
    html = _render('{% cal_include "view_label" mode="daily" %}[{{ mode }}]', mode="outer")

    assert html.endswith("[outer]")


def test_cal_include_looks_a_template_up_once_per_render():
    template = Template(
        "{% load cal_tags %}"
        '{% for m in modes %}{% cal_include "view_label" mode=m %}{% endfor %}',
    )

    with mock.patch(
        "htmx_calendar.templatetags.cal_tags.select_template",
        wraps=select_template,
    ) as spy:
        template.render(Context({"modes": ["daily", "weekly", "monthly"]}))

    assert spy.call_count == 1
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_templating.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'htmx_calendar.templating'`.

- [ ] **Step 3: Write `htmx_calendar/templating.py`**

```python
"""Template short names and template sets.

Every package template has a short name, its file name without extension. A
template set is a directory ``htmx_calendar/sets/<set>/`` holding
``<name>.html`` files for the templates it replaces; a template the set does
not hold falls back to the package's own.
"""

PAGE_TEMPLATES = frozenset({
    "base",
    "cms_monthly_calendar",
    "daily_calendar",
    "event_detail",
    "modal_form",
    "monthly_calendar",
    "weekly_calendar",
    "yearly_calendar",
})


def template_path(name):
    """Return the package's own path for the template called ``name``."""
    if name in PAGE_TEMPLATES:
        return f"htmx_calendar/{name}.html"
    return f"htmx_calendar/components/{name}.html"


def template_names(name, template_set=""):
    """Return the paths to try for ``name``: the set's file first, if any."""
    if template_set:
        return [f"htmx_calendar/sets/{template_set}/{name}.html", template_path(name)]
    return [template_path(name)]
```

- [ ] **Step 4: Add `{% cal_include %}`**

In `htmx_calendar/templatetags/cal_tags.py`, add the imports:

```python
from django.template.loader import select_template

from htmx_calendar.templating import template_names
```

and the tag:

```python
@register.simple_tag(takes_context=True)
def cal_include(context, name, **kwargs):
    """Render the package template ``name`` from the calendar's template set.

    Usage::

        {% cal_include "monthly_day" %}
        {% cal_include "form_field" field=form.title %}

    Like ``{% include %}``, the template sees the whole context; keyword
    arguments are added for this template only. The set comes from
    ``cal_options.template_set``; without one, the package's template is used.
    The chosen template is kept in the render context, as ``{% include %}``
    keeps its own, so a template included in a loop is looked up once.
    """
    options = context.get("cal_options")
    template_set = getattr(options, "template_set", "") or ""
    chosen = context.render_context.dicts[0].setdefault("htmx_calendar.cal_include", {})
    key = (template_set, name)
    if key not in chosen:
        chosen[key] = select_template(template_names(name, template_set)).template
    with context.push(**kwargs):
        return chosen[key].render(context)
```

- [ ] **Step 5: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_templating.py -q`
Expected: 10 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 6: Commit**

```bash
git add htmx_calendar/templating.py htmx_calendar/templatetags/cal_tags.py tests/core/test_templating.py tests/templates/htmx_calendar/sets
git commit -m "feat: template short names and the cal_include tag"
```

---

### Task 2: Render every package template through the calendar's set

**Files:**
- Create: `htmx_calendar/rendering.py`, `tests/core/test_template_sets.py`, `tests/templates/htmx_calendar/sets/testset/monthly_day.html`, `tests/templates/htmx_calendar/sets/testset/event_detail.html`, `tests/templates/htmx_calendar/sets/testset/base.html`
- Modify: `htmx_calendar/views.py`; the 13 templates under `htmx_calendar/templates/htmx_calendar/` that include a component (not `cms_monthly_calendar.html`); the four grid components, `event_detail.html` and `modal_form.html` for `hx-vals`.

**Interfaces:**
- Consumes: `template_names`, `{% cal_include %}` (Task 1); `calendar_options(calendar, embed=None)`, `registered_template_sets()` (`htmx_calendar.options`); `visible_statuses` (`htmx_calendar.permissions`); the test set `labelset` (Task 1).
- Produces, in `htmx_calendar.rendering`: `CONTEXT_BUILDERS` (mode → `get_*_context`); `embed_from_request(request) -> dict` (`{"template_set": name}` for a registered `set` in GET or POST, else `{}`); `embed_context(calendar, embed) -> {"cal_options": CalendarOptions, "cal_embed_vals": str}`; `grid_context(request, calendar, mode, cal_context, **date_kwargs) -> dict`, where `cal_context` is what `embed_context` returned. Template context variables `cal_options`, `cal_embed_vals` (JSON for `hx-vals`, empty when the set does not come from the embed), and `cal_base` (pages only).

- [ ] **Step 1: Write the test sets and tests**

Create the test set files:

`tests/templates/htmx_calendar/sets/testset/monthly_day.html`:

```django
<div data-test-set-day>{{ d.date|date:'j' }}</div>
```

`tests/templates/htmx_calendar/sets/testset/event_detail.html`:

```django
<article data-test-set-detail>{{ event.title }}</article>
```

`tests/templates/htmx_calendar/sets/testset/base.html`:

```django
{% extends calendar_base_template %}
{% block content %}<main data-test-set-base>{% block calendar_content %}{% endblock calendar_content %}</main>{% endblock content %}
```

Create `tests/core/test_template_sets.py`:

```python
from unittest import mock

import pytest
from django.template.loader import select_template
from django.urls import reverse

from tests.core.helpers import event_url
from tests.core.helpers import linked_event

FRAGMENT = {"HTTP_HX_REQUEST": "true"}


def _vals(name):
    return f'hx-vals="{{&quot;set&quot;: &quot;{name}&quot;}}"'


def _monthly(calendar, **kwargs):
    return reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": calendar.slug, **kwargs},
    )


@pytest.fixture(autouse=True)
def registered_sets(settings):
    settings.CALENDAR_TEMPLATE_SETS = {"testset": "Test set", "labelset": "Label set"}


@pytest.fixture
def calendar_with_set(calendar):
    calendar.template_set = "testset"
    calendar.save()
    return calendar


@pytest.mark.django_db
def test_calendar_with_a_set_uses_the_set_component(client, calendar_with_set):
    body = client.get(_monthly(calendar_with_set), **FRAGMENT).content.decode()

    assert "data-test-set-day" in body


@pytest.mark.django_db
def test_calendar_without_a_set_uses_the_package_component(client, calendar):
    body = client.get(_monthly(calendar), **FRAGMENT).content.decode()

    assert "data-test-set-day" not in body
    assert "data-is-in-current-month" in body


@pytest.mark.django_db
def test_page_extends_the_set_base(client, calendar_with_set):
    body = client.get(_monthly(calendar_with_set)).content.decode()

    assert "data-test-set-base" in body
    assert "data-test-set-day" in body


@pytest.mark.django_db
def test_set_parameter_selects_a_registered_set_and_is_repeated(client, calendar):
    body = client.get(_monthly(calendar) + "?set=testset", **FRAGMENT).content.decode()

    assert "data-test-set-day" in body
    assert _vals("testset") in body


@pytest.mark.django_db
def test_unregistered_set_parameter_is_ignored(client, calendar):
    body = client.get(_monthly(calendar) + "?set=nope", **FRAGMENT).content.decode()

    assert "data-test-set-day" not in body
    assert "hx-vals" not in body


@pytest.mark.django_db
def test_set_from_the_calendar_field_is_not_repeated(client, calendar_with_set):
    body = client.get(_monthly(calendar_with_set), **FRAGMENT).content.decode()

    assert "hx-vals" not in body


@pytest.mark.django_db
def test_event_summary_uses_the_set(client, calendar_with_set, event_factory):
    event = linked_event(event_factory, calendar_with_set, title="Fair")

    body = client.get(event_url("event_detail", calendar_with_set, event)).content.decode()

    assert "data-test-set-detail" in body


@pytest.mark.django_db
def test_event_summary_repeats_the_embedded_set(client, calendar, event_factory):
    event = linked_event(event_factory, calendar, title="Fair")
    url = event_url("event_detail", calendar, event) + "?set=labelset"

    body = client.get(url).content.decode()

    assert _vals("labelset") in body


@pytest.mark.django_db
def test_form_repeats_the_embedded_set(client, calendar, staff_user):
    client.force_login(staff_user)
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})

    body = client.get(url + "?set=testset").content.decode()

    assert _vals("testset") in body


@pytest.mark.django_db
def test_day_cell_is_looked_up_once_per_render(client, calendar):
    with mock.patch(
        "htmx_calendar.templatetags.cal_tags.select_template",
        wraps=select_template,
    ) as spy:
        client.get(_monthly(calendar), **FRAGMENT)

    day_lookups = [
        call
        for call in spy.call_args_list
        if call.args[0][-1] == "htmx_calendar/components/monthly_day.html"
    ]
    assert len(day_lookups) == 1
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_template_sets.py -q`
Expected: 7 failed, 3 passed. The three that pass already (`test_calendar_without_a_set_uses_the_package_component`, `test_unregistered_set_parameter_is_ignored`, `test_set_from_the_calendar_field_is_not_repeated`) guard the change.

- [ ] **Step 3: Write `htmx_calendar/rendering.py`**

```python
"""The context calendar fragments are rendered with, for views and tags."""

import json

from .options import calendar_options
from .options import registered_template_sets
from .permissions import visible_statuses
from .services import get_daily_context
from .services import get_monthly_context
from .services import get_weekly_context
from .services import get_yearly_context

CONTEXT_BUILDERS = {
    "daily": get_daily_context,
    "weekly": get_weekly_context,
    "monthly": get_monthly_context,
    "yearly": get_yearly_context,
}


def embed_from_request(request):
    """Return the embed layer a request asks for: a registered ``set``."""
    name = request.GET.get("set") or request.POST.get("set")
    if name and name in registered_template_sets():
        return {"template_set": name}
    return {}


def embed_context(calendar, embed):
    """Return ``cal_options`` and ``cal_embed_vals`` for rendering ``calendar``.

    ``cal_embed_vals`` is the JSON for an ``hx-vals`` attribute: it makes every
    HTMX request sent from inside the rendered fragment repeat the embed's set.
    It is empty when the set does not come from the embed.
    """
    options = calendar_options(calendar, embed=embed)
    embedded_set = embed.get("template_set")
    if embedded_set and options.template_set == embedded_set:
        vals = json.dumps({"set": embedded_set})
    else:
        vals = ""
    return {"cal_options": options, "cal_embed_vals": vals}


def grid_context(request, calendar, mode, cal_context, **date_kwargs):
    """Return the full context for one of the four grids.

    ``cal_context`` is what :func:`embed_context` returned for ``calendar``.
    """
    ctx = CONTEXT_BUILDERS[mode](
        calendar,
        statuses=visible_statuses(request.user, calendar),
        **date_kwargs,
    )
    ctx.update(cal_context)
    return ctx
```

- [ ] **Step 4: Render the views through the set**

In `htmx_calendar/views.py`:

Add the imports (keep the module's one-import-per-line style, in sorted position):

```python
from django.template.loader import select_template

from .rendering import embed_context
from .rendering import embed_from_request
from .rendering import grid_context
from .templating import template_names
```

and delete the four imports of `get_daily_context`, `get_monthly_context`, `get_weekly_context` and `get_yearly_context`.

Delete `get_template_for_mode`, and replace `_render_grid` with:

```python
def _render_grid(request, calendar, mode, **date_kwargs):
    """Render one of the four grids, if the calendar offers it."""
    cal_context = embed_context(calendar, embed_from_request(request))
    options = cal_context["cal_options"]
    if mode not in options.views:
        raise Http404
    ctx = grid_context(request, calendar, mode, cal_context, **date_kwargs)
    if request.headers.get("HX-Request") == "true":
        names = template_names(f"{mode}_grid", options.template_set)
    else:
        names = template_names(f"{mode}_calendar", options.template_set)
        ctx["cal_base"] = select_template(template_names("base", options.template_set))
    return render(request, names, ctx)
```

In the four grid views, remove the context-builder argument from each `_render_grid(...)` call: `get_daily_context`, `get_weekly_context`, `get_monthly_context`, `get_yearly_context` (for example `_render_grid(request, calendar, "weekly", get_weekly_context, year=year, week=week)` becomes `_render_grid(request, calendar, "weekly", year=year, week=week)`).

In `add_event_view`, `edit_event_view` and `event_detail_view`, change the final `return render(...)` the same way:
- before it, add `cal_context = embed_context(calendar, embed_from_request(request))`;
- its template argument becomes `template_names("modal_form", cal_context["cal_options"].template_set)` (add and edit) or `template_names("event_detail", cal_context["cal_options"].template_set)` (detail);
- its context dict starts with `**cal_context,` followed by the existing keys.

Run: `grep -n -e '"htmx_calendar/' -e "get_template_for_mode" -e "get_[a-z]*_context" htmx_calendar/views.py`
Expected: no output.

- [ ] **Step 5: Convert the package templates**

```bash
.venv/bin/python - <<'PY'
import re
from pathlib import Path

root = Path("htmx_calendar/templates/htmx_calendar")
include = re.compile(r'\{% include "htmx_calendar/components/(\w+)\.html"(?: with ([^%]+?))? %\}')
pages = {"monthly_calendar.html", "weekly_calendar.html", "daily_calendar.html", "yearly_calendar.html"}
old_extends = '{% extends "htmx_calendar/base.html" %}'
new_extends = '{% extends cal_base|default:"htmx_calendar/base.html" %}\n{% load cal_tags %}'


def to_cal_include(match):
    args = f" {match[2]}" if match[2] else ""
    return f'{{% cal_include "{match[1]}"{args} %}}'


changed = 0
for path in sorted(root.rglob("*.html")):
    if path.name == "cms_monthly_calendar.html":
        continue
    text = path.read_text()
    text, count = include.subn(to_cal_include, text)
    if not count:
        continue
    if path.name in pages:
        assert text.startswith(old_extends), path
        text = text.replace(old_extends, new_extends, 1)
    elif "cal_tags" not in text:
        text = "{% load cal_tags %}\n" + text
    path.write_text(text)
    changed += 1
print("files with includes converted:", changed)
PY
```

Expected: `files with includes converted: 13`.

Run: `grep -rn '{% include "htmx_calendar' htmx_calendar/templates`
Expected: one line, in `cms_monthly_calendar.html`.

- [ ] **Step 6: Repeat the embed's set from fragments, the summary and the form**

The attribute goes before each grid root's `hx-swap="outerHTML"` line, which is inside the opening tag in all four grids (in `yearly_grid.html` that line also closes the tag).

```bash
.venv/bin/python - <<'PY'
from pathlib import Path

components = Path("htmx_calendar/templates/htmx_calendar/components")
attribute = '{% if cal_embed_vals %}hx-vals="{{ cal_embed_vals }}"{% endif %}'
for name in ["monthly_grid", "weekly_grid", "daily_grid", "yearly_grid"]:
    path = components / f"{name}.html"
    lines = path.read_text().splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if 'hx-swap="outerHTML"' in line)
    assert index < 8, (path, index)
    indent = lines[index][: len(lines[index]) - len(lines[index].lstrip())]
    lines.insert(index, f"{indent}{attribute}\n")
    path.write_text("".join(lines))

detail = Path("htmx_calendar/templates/htmx_calendar/event_detail.html")
text = detail.read_text()
assert text.count("<article data-cal-event-detail>") == 1
detail.write_text(text.replace(
    "<article data-cal-event-detail>",
    f"<article data-cal-event-detail {attribute}>",
))

form = Path("htmx_calendar/templates/htmx_calendar/modal_form.html")
text = form.read_text()
assert text.count("      data-cal-event-form\n") == 1
form.write_text(text.replace(
    "      data-cal-event-form\n",
    f"      data-cal-event-form\n      {attribute}\n",
))
print("ok")
PY
```

Expected: `ok`.

Run: `grep -rl "cal_embed_vals" htmx_calendar/templates`
Expected: exactly six files: `monthly_grid.html`, `weekly_grid.html`, `daily_grid.html`, `yearly_grid.html`, `event_detail.html`, `modal_form.html`.

- [ ] **Step 7: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_template_sets.py -q`
Expected: 10 passed.

Run: `make test`
Expected: both suites pass (the existing `resp.templates` checks in `tests/core/test_views.py` still find the grid templates by name).

- [ ] **Step 8: Commit**

```bash
git add -A htmx_calendar tests
git commit -m "feat: render every package template through the calendar's template set"
```

---

### Task 3: Blocks a set can replace

**Files:**
- Modify: `htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html`, `monthly_day.html`, `header_section.html`, `htmx_calendar/templates/htmx_calendar/modal_form.html`, `tests/core/test_template_sets.py`
- Create: `tests/templates/htmx_calendar/sets/blockset/monthly_day_events.html`

**Interfaces:**
- Consumes: `cal_include` (Task 1); the converted templates and `FRAGMENT`, `_monthly` in `tests/core/test_template_sets.py` (Task 2); the `populated_calendar` fixture (`tests/conftest.py`: Alpha at 9:00, Beta at 11:00 and Gamma at 14:00 on 10 March 2026, among others).
- Produces block names: `event_line` (in `monthly_day_events.html`, around each event's link), `cell_body` (in `monthly_day.html`, around the day's event list), `header_left` and `header_right` (in `header_section.html`), `form_footer` (in `modal_form.html`).

- [ ] **Step 1: Write the test**

Create `tests/templates/htmx_calendar/sets/blockset/monthly_day_events.html`:

```django
{% extends "htmx_calendar/components/monthly_day_events.html" %}
{% block event_line %}<span data-test-event-line>{{ e.title }}</span>{% endblock event_line %}
```

Append to `tests/core/test_template_sets.py`:

```python
@pytest.mark.django_db
def test_set_can_replace_one_block_of_a_package_template(
    client,
    populated_calendar,
    settings,
):
    settings.CALENDAR_TEMPLATE_SETS = {"blockset": "Block set"}
    populated_calendar.template_set = "blockset"
    populated_calendar.save()

    response = client.get(_monthly(populated_calendar, year=2026, month=3), **FRAGMENT)

    body = response.content.decode()
    assert "<span data-test-event-line>Alpha</span>" in body
    assert "<span data-test-event-line>Beta</span>" in body
    assert "data-is-in-current-month" in body
```

Run: `.venv/bin/python -m pytest tests/core/test_template_sets.py -q -k replace_one_block`
Expected: FAIL on the first assertion (the package template has no `event_line` block, so the set's block is never used).

- [ ] **Step 2: Add the blocks**

- `monthly_day_events.html`: inside each `<li …>`, wrap the whole `<a …>…</a>` element in `{% block event_line %}` … `{% endblock event_line %}`.
- `monthly_day.html`: wrap the line `{% cal_include "monthly_day_events" %}` in `{% block cell_body %}` … `{% endblock cell_body %}`.
- `header_section.html`: wrap the line `{% cal_include "calendar_label" mode=view_mode %}` in `{% block header_left %}` … `{% endblock header_left %}`, and the `<div class="flex items-center">` element that follows it (to its matching `</div>`, just before `</header>`) in `{% block header_right %}` … `{% endblock header_right %}`.
- `modal_form.html`: wrap the footer, the `{% if can_edit %}` … `{% endif %}` after the form fields (the one holding the Delete, Cancel and Save buttons), in `{% block form_footer %}` … `{% endblock form_footer %}`.

Change nothing else in those files.

Run: `grep -rn -e "block event_line" -e "block cell_body" -e "block header_left" -e "block header_right" -e "block form_footer" htmx_calendar/templates`
Expected: five lines, one per block.

- [ ] **Step 3: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_template_sets.py -q`
Expected: 11 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 4: Commit**

```bash
git add -A htmx_calendar tests
git commit -m "feat: named blocks a template set can replace"
```

---

### Task 4: `{% render_calendar %}`

**Files:**
- Modify: `htmx_calendar/templatetags/cal_tags.py`
- Create: `tests/core/test_render_calendar.py`

**Interfaces:**
- Consumes: `embed_context`, `grid_context` (Task 2); `template_names` (Task 1); `can` (already imported in `cal_tags`), `ACTION_VIEW`; the test set `testset` (Task 2); `tests.core.policies.PrivatePolicy` (view for authenticated users only).
- Produces: tag `{% render_calendar calendar [view="monthly"] [set="name"] %}`.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_render_calendar.py`:

```python
import pytest
from django.contrib.auth.models import AnonymousUser
from django.template import Context
from django.template import Template

PRIVATE = "tests.core.policies.PrivatePolicy"


def _render(source, **context):
    return Template("{% load cal_tags %}" + source).render(Context(context))


@pytest.fixture
def page_request(rf, calendar):
    request = rf.get("/")
    request.user = AnonymousUser()
    request.site = calendar.site
    return request


@pytest.mark.django_db
def test_renders_the_default_view_inline(page_request, calendar):
    html = _render("{% render_calendar calendar %}", request=page_request, calendar=calendar)

    assert f'id="{calendar.slug}-monthly-grid"' in html


@pytest.mark.django_db
def test_renders_the_requested_view(page_request, calendar):
    html = _render(
        '{% render_calendar calendar view="weekly" %}',
        request=page_request,
        calendar=calendar,
    )

    assert f'id="{calendar.slug}-weekly-grid"' in html


@pytest.mark.django_db
def test_renders_the_requested_set_and_repeats_it(page_request, calendar, settings):
    settings.CALENDAR_TEMPLATE_SETS = {"testset": "Test set"}

    html = _render(
        '{% render_calendar calendar set="testset" %}',
        request=page_request,
        calendar=calendar,
    )

    assert "data-test-set-day" in html
    assert 'hx-vals="{&quot;set&quot;: &quot;testset&quot;}"' in html


@pytest.mark.django_db
def test_renders_nothing_without_view_permission(page_request, calendar, settings):
    settings.CALENDAR_POLICY = PRIVATE

    html = _render("{% render_calendar calendar %}", request=page_request, calendar=calendar)

    assert html.strip() == ""


@pytest.mark.django_db
def test_renders_nothing_for_a_view_not_offered(page_request, calendar):
    calendar.views = ["monthly"]
    calendar.save()

    html = _render(
        '{% render_calendar calendar view="weekly" %}',
        request=page_request,
        calendar=calendar,
    )

    assert html.strip() == ""


@pytest.mark.django_db
def test_renders_nothing_for_an_unknown_view(page_request, calendar):
    html = _render(
        '{% render_calendar calendar view="agenda" %}',
        request=page_request,
        calendar=calendar,
    )

    assert html.strip() == ""


@pytest.mark.django_db
def test_renders_nothing_without_a_request(calendar):
    assert _render("{% render_calendar calendar %}", calendar=calendar).strip() == ""
```

Run: `.venv/bin/python -m pytest tests/core/test_render_calendar.py -q`
Expected: 7 failed, each with `TemplateSyntaxError: Invalid block tag … 'render_calendar'`.

- [ ] **Step 2: Add the tag**

In `htmx_calendar/templatetags/cal_tags.py`, add the imports:

```python
from django.template.loader import render_to_string

from htmx_calendar.permissions import ACTION_VIEW
from htmx_calendar.rendering import embed_context
from htmx_calendar.rendering import grid_context
```

and the tag:

```python
@register.simple_tag(takes_context=True)
def render_calendar(context, calendar, view=None, set=None):  # noqa: A002
    """Render a calendar's grid inline.

    Usage::

        {% render_calendar calendar %}
        {% render_calendar calendar view="monthly" set="compact" %}

    ``set`` is the embed layer of the calendar's options; ``view`` defaults to
    the calendar's default view. HTMX navigation inside the grid needs the
    package's URLs to be mounted. Needs ``request`` in the context; renders
    nothing without one, when the user may not view the calendar, or when
    ``view`` is not offered.
    """
    request = context.get("request")
    if request is None or calendar is None:
        return ""
    if not can(request.user, ACTION_VIEW, calendar):
        return ""
    cal_context = embed_context(calendar, {"template_set": set} if set else {})
    options = cal_context["cal_options"]
    mode = view or options.default_view
    if mode not in options.views:
        return ""
    return render_to_string(
        template_names(f"{mode}_grid", options.template_set),
        grid_context(request, calendar, mode, cal_context),
        request=request,
    )
```

- [ ] **Step 3: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_render_calendar.py -q`
Expected: 7 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 4: Commit**

```bash
git add htmx_calendar/templatetags/cal_tags.py tests/core/test_render_calendar.py
git commit -m "feat: render_calendar renders a calendar inline"
```

---

### Task 5: Docs and the final checks

**Files:**
- Modify: `README.md`, `CHANGELOG.md`

- [ ] **Step 1: README**

In section 6 ("Template customisation"):

- Replace the whole subsection "### Overriding components" (its heading and paragraph) with:

````markdown
### Template sets

Every piece of the UI is a package template with a short name, its file
name: `monthly_grid`, `monthly_day`, `monthly_day_events`, `header_section`,
`event_detail`, `modal_form`, `form_field`, … A **template set** replaces
some of them for the calendars that use it, and only those:

1. Register it: `CALENDAR_TEMPLATE_SETS = {"renaud": "Renaud"}`.
2. Put the replacements in any template directory, under
   `htmx_calendar/sets/renaud/<name>.html`. A template the set does not hold
   falls back to the package's.
3. Choose the set per calendar (the calendar's "template set" field), per
   project (`CALENDAR_RULES` or `CALENDAR_DEFAULTS`), or per embed
   (`{% render_calendar calendar set="renaud" %}`, or `?set=renaud` on a
   grid URL).

A set file can also change a single part of a package template by
extending it:

```django
{# htmx_calendar/sets/renaud/monthly_day_events.html #}
{% extends "htmx_calendar/components/monthly_day_events.html" %}
{% block event_line %}<span class="dot"></span>{{ e.title }}{% endblock event_line %}
```

Blocks available: `event_line` and `cell_body` (month cells),
`header_left` and `header_right` (grid header), `form_footer` (event form).

Inside package templates, components are pulled in with
`{% cal_include "<name>" %}`, which follows the calendar's set; use it in
your set files too. A template you put at a package path itself (e.g.
`htmx_calendar/components/monthly_day.html`, in a template directory that
comes before `htmx_calendar`) still overrides it for every calendar.
````

- In the subsection "### Embedding the calendar in your own page", add after its numbered list:

````markdown
Or render it inline, without a lazy load (steps 1 and 2 still apply):

```django
{% load cal_tags %}
{% render_calendar calendar view="monthly" set="compact" %}
```

`view` and `set` are optional. The tag needs `request` in the context and
renders nothing when the visitor may not view the calendar. Navigation
inside the grid keeps the set.
````

- In section 7's options table, the `template_set` row's meaning "A registered template set (used from a later release)" becomes "A registered template set (section 6)".

- [ ] **Step 2: CHANGELOG**

In `[Unreleased]` → "### Added":

- The first bullet's opening "Per-calendar options (`views`, `default_view`, and `template_set` and `label_providers` for later releases)" becomes "Per-calendar options (`views`, `default_view`, `template_set`, and `label_providers` for a later release)"; keep the rest of the bullet.
- Add these bullets at the end of the list:

```markdown
- **Template sets**: a set replaces some package templates for the calendars
  that use it, chosen per calendar, per project or per embed; a set file can
  extend a package template and replace one block (`event_line`,
  `cell_body`, `header_left`, `header_right`, `form_footer`).
- `{% cal_include "<name>" %}`, which package templates now use for their
  components.
- `{% render_calendar calendar [view=…] [set=…] %}` renders a calendar
  inline. A request's `set` parameter (registered sets only) selects the set
  for that request, and HTMX navigation inside an embed keeps it.
```

In "### Upgrading (multi_site)", insert a new step 5 after step 4, and renumber the current steps 5 and 6 to 6 and 7:

```markdown
5. renaud's template overrides sit at the package paths, so they apply to
   every site of multi_site, naturalistes included. Move each of them from
   `templates/htmx_calendar/components/<name>.html` (or
   `templates/htmx_calendar/<name>.html`) to
   `templates/htmx_calendar/sets/renaud/<name>.html`, add
   `CALENDAR_TEMPLATE_SETS = {"renaud": "Renaud"}`, and choose that set for
   renaud's calendar in the Wagtail snippet (or return
   `{"template_set": "renaud"}` for renaud's site from `CALENDAR_RULES`).
```

- [ ] **Step 3: Final checks**

Run: `make test`
Expected: both suites pass.

Run: `make test-matrix` (redirected to a file; at least 10 minutes' timeout)
Expected: six environments `OK` and `congratulations`.

Run: `make check-sandbox`
Expected: `Sandbox OK` twice.

- [ ] **Step 4: Commit**

```bash
git add README.md CHANGELOG.md
git commit -m "docs: template sets and render_calendar"
```

---

## Noticed while planning, not in this plan

- The frozen django CMS plugin keeps a plain `{% include %}` of the monthly grid, so it ignores template sets as it already ignores the other options.
- A refused `{% render_calendar %}` renders nothing, while a refused lazy-loaded embed (`hx-get` on the grid URL) still sends an anonymous visitor's whole page to login. A host that embeds private calendars on public pages should use the tag.
