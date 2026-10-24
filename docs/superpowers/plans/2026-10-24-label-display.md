# Label display — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let each calendar choose what appears above its grid: nothing, a colour legend, or the legend with its filter.

**Architecture:** A fifth calendar option, `label_display`, resolved through the existing chain in `htmx_calendar/options.py` and stored on a new blank-able `Calendar` field. `rendering.grid_context` reads it: with `none` it computes no legend, with `legend` it keeps the legend but drops any `label=` selection, with `filter` it behaves as today. `header_section` includes a new `label_legend` component or the existing `label_filter`.

**Tech Stack:** Django 5.2–6.1, htmx 2, Wagtail (snippet panels), pytest-django, tox.

**Spec:** `docs/superpowers/specs/2026-10-24-label-display-design.md`.

## Global Constraints

- Option `label_display`; values `none`, `legend`, `filter`; package default `none`.
- `Calendar.label_display`: `CharField`, `max_length=10`, `blank=True`, choices from `label_display_choices`, verbose name `"labels above the grid"`. Blank defers to `CALENDAR_RULES`, then `CALENDAR_DEFAULTS`, then the package default.
- Choice labels: `none` "Nothing", `legend` "Legend", `filter` "Legend with filter". French: "étiquettes au-dessus de la grille"; "Rien", "Légende", "Légende avec filtre".
- Nothing puts `label_display` in the embed layer: `embed_from_request`, `embed_context` and `{% render_calendar %}` do not change.
- Only `filter` lets a request's `label=` values narrow the grid; `cal_selected_labels` is empty otherwise.
- Labels are unaffected whatever the choice: event colours (`data-cal-labels`, `--cal-event-colour`), the labels in the summary, the label fields of the event form.
- No CHANGELOG "Breaking" entry (the legend and filter were never released).
- django CMS files (`cms_plugins.py`, `cms_monthly_calendar.html`) are frozen. No Django signal receivers.
- Test conventions from `CLAUDE.md`: pytest-django fixtures (`rf`, `client`, `settings`, `caplog`, `django_assert_max_num_queries`), no `override_settings`, imports at module top level, two blank lines between top-level definitions.

## Review Focus

1. **An old link with `label=` on a calendar not set to `filter`.** The whole grid shows and nothing is marked selected. Test: Task 2 `test_label_in_the_request_only_narrows_with_the_filter`.
2. **A calendar set to `legend` whose visible events carry no labels.** Nothing renders above the grid (no empty legend bar) and the grid root has no `hx-include`. Test: Task 2 `test_legend_without_labels_renders_nothing`.
3. **A project writing a boolean for the option, as if it were a switch** (`True`, `False`). `CALENDAR_DEFAULTS` fails the system check (E003); from `CALENDAR_RULES` or the field it is skipped with a warning and the next layer applies. Tests: Task 1 `test_invalid_default_label_display`, `test_invalid_label_display_falls_back_with_a_warning`.
4. **Two calendars on one page with different choices.** Each follows its own. Test: Task 2 `test_each_embedded_calendar_follows_its_own_choice`.
5. **A calendar left on the default `none`.** Its events keep their colours and labels in every grid. Test: Task 2 `test_nothing_above_the_grid_by_default` (asserts `data-cal-labels` too). The event form's label fields under `none` are covered by `tests/core/test_label_form.py`, which runs on the default calendar and must keep passing unchanged.

---

### Task 1: The `label_display` option and its calendar field

**Files:**
- Modify: `htmx_calendar/options.py`
- Modify: `htmx_calendar/models.py` (`Calendar`, after `default_view`; the `.options` imports)
- Create: `htmx_calendar/migrations/0018_calendar_label_display.py` (generated)
- Modify: `htmx_calendar/wagtail_hooks.py` (`CalendarSnippetViewSet.panels`)
- Modify: `htmx_calendar/locale/fr/LC_MESSAGES/django.po`, `django.mo`
- Modify: `README.md` (section 7), `CHANGELOG.md` (Unreleased → Added)
- Test: `tests/core/test_options.py`, `tests/core/test_checks.py`, `tests/core/test_admin.py`, `tests/core/test_i18n.py`, `tests/core/test_templating.py`, `tests/integration/wagtail/test_wagtail.py`

**Interfaces:**
- Produces: `htmx_calendar.options.LABEL_DISPLAYS = ("none", "legend", "filter")`; `htmx_calendar.options.label_display_choices() -> list[tuple[str, str]]`; `CalendarOptions.label_display: str` (last field); `Calendar.label_display` (str, `""` when unset).

- [ ] **Step 1: Write the failing tests**

In `tests/core/test_options.py`:

- Add module-level rules beside the existing ones:

```python
FILTER_RULES = "tests.core.test_options.filter_rule"
SWITCH_RULES = "tests.core.test_options.switch_rule"


def filter_rule(calendar):  # noqa: ARG001
    return {"label_display": "filter"}


def switch_rule(calendar):  # noqa: ARG001
    return {"label_display": True}
```

- `test_package_defaults_apply_without_settings`: add `label_display="none"` to the expected `CalendarOptions`.
- `test_options_are_stored_on_the_calendar`: set `calendar.label_display = "legend"` before saving, and add `label_display="legend"` to the expected `CalendarOptions`.
- New tests:

```python
@pytest.mark.django_db
def test_label_display_follows_the_chain(calendar, settings):
    settings.CALENDAR_DEFAULTS = {"label_display": "legend"}
    assert calendar_options(calendar).label_display == "legend"

    settings.CALENDAR_RULES = FILTER_RULES
    assert calendar_options(calendar).label_display == "filter"

    calendar.label_display = "none"
    assert calendar_options(calendar).label_display == "none"


@pytest.mark.django_db
def test_invalid_label_display_falls_back_with_a_warning(calendar, settings, caplog):
    settings.CALENDAR_DEFAULTS = {"label_display": "legend"}
    settings.CALENDAR_RULES = SWITCH_RULES

    with caplog.at_level(logging.WARNING, logger="htmx_calendar.options"):
        options = calendar_options(calendar)

    assert options.label_display == "legend"
    assert "label_display True from CALENDAR_RULES" in caplog.text
```

In `tests/core/test_templating.py`, `_options`: add `label_display="none"` (the dataclass has no defaults).

In `tests/core/test_checks.py`:

```python
@pytest.mark.parametrize("value", ["checkboxes", True])
def test_invalid_default_label_display(settings, value):
    settings.CALENDAR_DEFAULTS = {"label_display": value}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E003"]


def test_valid_default_label_display(settings):
    settings.CALENDAR_DEFAULTS = {"label_display": "filter"}

    assert check_calendar_settings() == []
```

In `tests/core/test_admin.py`:

```python
def test_admin_offers_the_label_displays(form_class):
    field = form_class.base_fields["label_display"]

    assert [value for value, _label in field.choices] == ["", "none", "legend", "filter"]
```

and in `test_admin_form_saves_the_options`, add `"label_display": "legend"` to `data` and `assert calendar.label_display == "legend"`.

In `tests/core/test_i18n.py` (import `label_display_choices` from `htmx_calendar.options` and `Calendar` from `htmx_calendar.models`):

```python
def test_label_display_strings_are_french():
    with translation.override("fr"):
        choices = [(value, str(label)) for value, label in label_display_choices()]
        verbose_name = str(Calendar._meta.get_field("label_display").verbose_name)  # noqa: SLF001

    assert choices == [("none", "Rien"), ("legend", "Légende"), ("filter", "Légende avec filtre")]
    assert verbose_name == "étiquettes au-dessus de la grille"
```

In `tests/integration/wagtail/test_wagtail.py`, `test_snippet_form_offers_the_calendar_options`: add `assert "label_display" in fields`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `rtk proxy -- .venv/bin/python -m pytest tests/core/test_options.py tests/core/test_checks.py tests/core/test_admin.py tests/core/test_i18n.py tests/core/test_templating.py -q`
Expected: FAIL. `test_i18n.py` cannot import `label_display_choices`; the other files fail on the missing `label_display` (`TypeError: … unexpected keyword argument 'label_display'`, `KeyError: 'label_display'`, and the option assertions).

- [ ] **Step 3: The option, in `htmx_calendar/options.py`**

- `LABEL_DISPLAYS = ("none", "legend", "filter")` beside `VIEW_NAMES`.
- `"label_display"` appended to `OPTION_NAMES`; `"label_display": "none"` in `PACKAGE_DEFAULTS`; `label_display: str` appended to `CalendarOptions`; `label_display=resolved["label_display"]` in the `CalendarOptions(...)` that `calendar_options` returns.
- `label_display_choices()` after `view_choices()`, returning `[("none", _("Nothing")), ("legend", _("Legend")), ("filter", _("Legend with filter"))]`.
- `is_valid_option`: `label_display` is valid when `value in LABEL_DISPLAYS`.
- Module docstring and `calendar_options` docstring: "four options" becomes "five options" where it says so.

- [ ] **Step 4: The field, the migration and the Wagtail panel**

`Calendar.label_display` per the Global Constraints, placed after `default_view`; import `label_display_choices` from `.options` (sorted, one per line).

Run: `.venv/bin/python manage.py makemigrations htmx_calendar --name calendar_label_display --settings=sandbox.plain.settings`
Expected: it writes `htmx_calendar/migrations/0018_calendar_label_display.py`, adding `label_display` to calendar.

Run: `.venv/bin/python manage.py makemigrations --check --dry-run --settings=sandbox.plain.settings`
Expected: `No changes detected`.

In `htmx_calendar/wagtail_hooks.py`, add `FieldPanel("label_display")` after `FieldPanel("label_providers")`.

- [ ] **Step 5: French translations**

From `htmx_calendar/` (the app directory, which holds `locale/`):

Run: `../.venv/bin/python ../manage.py makemessages -l fr --settings=sandbox.plain.settings`

In `htmx_calendar/locale/fr/LC_MESSAGES/django.po`, fill the new entries and check every `#, fuzzy` entry (correct it, then remove the flag):

| msgid | msgstr |
|---|---|
| labels above the grid | étiquettes au-dessus de la grille |
| Nothing | Rien |
| Legend | Légende |
| Legend with filter | Légende avec filtre |

Run: `../.venv/bin/python ../manage.py compilemessages -l fr --settings=sandbox.plain.settings`, then return to the repository root.

- [ ] **Step 6: Docs**

- `README.md` section 7: "Each calendar has four options" becomes "five options"; add a table row after `label_providers`: `` | `label_display` | Above the grid: nothing (`none`), the colour legend (`legend`), or the legend with its filter (`filter`) (section 8) | `none` | ``.
- `CHANGELOG.md`, Unreleased → Added, the "Per-calendar options" line: list `label_display` with the other four.

- [ ] **Step 7: Run the tests to verify they pass**

Run: `rtk proxy -- .venv/bin/python -m pytest tests/core/test_options.py tests/core/test_checks.py tests/core/test_admin.py tests/core/test_i18n.py tests/core/test_templating.py -q`
Expected: all pass.

Run: `make test`
Expected: both suites pass. Rendering does not read the option until Task 2, so the legend and filter tests still pass on the new `none` default.

- [ ] **Step 8: Commit**

```bash
git add htmx_calendar/options.py htmx_calendar/models.py htmx_calendar/migrations/0018_calendar_label_display.py htmx_calendar/wagtail_hooks.py htmx_calendar/locale/fr/LC_MESSAGES/django.po htmx_calendar/locale/fr/LC_MESSAGES/django.mo README.md CHANGELOG.md tests/core/test_options.py tests/core/test_checks.py tests/core/test_admin.py tests/core/test_i18n.py tests/core/test_templating.py tests/integration/wagtail/test_wagtail.py
git commit -m "feat: a label_display option per calendar"
```

---

### Task 2: Render nothing, a legend, or the filter

**Files:**
- Modify: `htmx_calendar/rendering.py` (`grid_context`)
- Modify: `htmx_calendar/templates/htmx_calendar/components/header_section.html:84`
- Create: `htmx_calendar/templates/htmx_calendar/components/label_legend.html`
- Modify: `README.md` (sections 6 and 8), `CHANGELOG.md` (Unreleased → Added, and Upgrading (multi_site) step 6)
- Test: `tests/core/test_label_rendering.py`, `tests/core/test_label_filtering.py`, `tests/core/test_visibility_views.py`, `tests/core/test_render_calendar.py`

**Interfaces:**
- Consumes: `CalendarOptions.label_display`, `Calendar.label_display` (Task 1).
- Produces: template component `label_legend` (context: `cal_label_groups`); its root carries `data-cal-label-legend`.

- [ ] **Step 1: Point the existing legend and filter tests at `filter`**

They assert today's behaviour, which is now opt-in. Change only their setup:

- `tests/core/test_label_filtering.py`, fixture `day`: set `calendar.label_display = "filter"` beside `calendar.label_providers`, before `calendar.save()`.
- `tests/core/test_visibility_views.py`, fixture `categorised`: set `calendar.label_display = "filter"` and save before returning. `test_a_provider_that_iterates_event_ids_renders`: set `calendar.label_display = "legend"` before `calendar.save()`.
- `tests/core/test_label_rendering.py`: add a fixture

```python
@pytest.fixture
def filtering(calendar):
    calendar.label_display = "filter"
    calendar.save()
```

and add `filtering` to the parameters of `test_legend_lists_the_labels`, `test_legend_checks_the_selected_labels`, `test_legend_refetches_the_grid_it_belongs_to`, `test_navigation_keeps_the_selected_labels` and `test_legend_checkboxes_have_ids_so_focus_survives_a_swap`.

- [ ] **Step 2: Write the failing tests**

In `tests/core/test_label_rendering.py` (`_grid`, `_url`, `_march_10`, `FRAGMENT`, `concert` and `show` already exist; `re` and `EventInCalendar` are already imported):

```python
def _root(body):
    return re.search(r'<div id="[^"]+-grid"[^>]*>', body).group(0)


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_nothing_above_the_grid_by_default(client, calendar, show, mode):
    body = _grid(client, calendar, mode)

    assert f'id="{calendar.slug}-label-filter"' not in body
    assert "data-cal-label-legend" not in body
    assert 'data-cal-label="category:concert"' not in body
    assert "hx-include" not in _root(body)
    if mode != "yearly":
        assert 'data-cal-labels="category:concert"' in body


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_legend_shows_the_labels_without_checkboxes(client, calendar, show, mode):
    calendar.label_display = "legend"
    calendar.save()

    body = _grid(client, calendar, mode)

    assert "data-cal-label-legend" in body
    assert ">Category<" in body
    assert 'data-cal-label="category:concert" style="--cal-event-colour: #ff0000"' in body
    assert f'id="{calendar.slug}-label-filter"' not in body
    assert 'type="checkbox"' not in body


@pytest.mark.django_db
def test_legend_without_labels_renders_nothing(client, calendar):
    calendar.label_display = "legend"
    calendar.save()

    body = _grid(client, calendar, "monthly")

    assert "data-cal-label-legend" not in body
    assert "hx-include" not in _root(body)


@pytest.mark.django_db
@pytest.mark.parametrize("display", ["none", "legend"])
def test_label_in_the_request_only_narrows_with_the_filter(
    client, calendar, show, event_factory, display,
):
    calendar.label_display = display
    calendar.save()
    _march_10(event_factory, calendar, "Plain")

    response = client.get(_url(calendar, "monthly") + "?label=category:concert", **FRAGMENT)
    body = response.content.decode()

    assert "Show" in body
    assert "Plain" in body
    assert response.context["cal_selected_labels"] == set()


@pytest.mark.django_db
@pytest.mark.parametrize("display", ["none", "legend", "filter"])
def test_grid_queries_do_not_grow_with_events_for_each_display(
    client, calendar, concert, event_factory, django_assert_max_num_queries, display,
):
    calendar.label_display = display
    calendar.save()

    def add(title):
        event = _march_10(event_factory, calendar, title)
        EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(concert)

    add("One")
    add("Two")
    _grid(client, calendar, "monthly")  # warm the Site cache, which the first request fills
    with django_assert_max_num_queries(100) as few:
        _grid(client, calendar, "monthly")
    for title in ("Three", "Four", "Five", "Six"):
        add(title)

    with django_assert_max_num_queries(100) as many:
        _grid(client, calendar, "monthly")

    assert len(many.captured_queries) == len(few.captured_queries)
```

(`_march_10` creates events at 10:00 on 10 March; that is enough for these tests. The `filter` case of the query test sends no `label=`; `test_label_queries_do_not_grow_with_events` in `test_label_filtering.py` already covers a selection.)

In `tests/core/test_render_calendar.py` (new top-level imports, one per line: `Calendar`, `EventCategory` and `EventInCalendar` from `htmx_calendar.models`; `linked_event` from `tests.core.helpers`):

```python
def _categorised(calendar, event_factory, display):
    calendar.label_display = display
    calendar.save()
    concert = EventCategory.objects.create(calendar=calendar, name="Concert")
    event = linked_event(event_factory, calendar, title="Show")
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(concert)
    return calendar


@pytest.mark.django_db
def test_each_embedded_calendar_follows_its_own_choice(page_request, calendar, event_factory):
    legend = _categorised(calendar, event_factory, "legend")
    other = Calendar.objects.create(site=calendar.site, name="Other", slug="other")
    filtered = _categorised(other, event_factory, "filter")

    html = _render(
        "{% render_calendar legend %}{% render_calendar filtered %}",
        request=page_request,
        legend=legend,
        filtered=filtered,
    )

    assert html.count("data-cal-label-legend") == 1
    assert 'id="other-label-filter"' in html
    assert 'id="test-calendar-label-filter"' not in html
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `rtk proxy -- .venv/bin/python -m pytest tests/core/test_label_rendering.py tests/core/test_label_filtering.py tests/core/test_visibility_views.py tests/core/test_render_calendar.py -q`
Expected: FAIL for `test_legend_shows_the_labels_without_checkboxes` and `test_each_embedded_calendar_follows_its_own_choice` (no `data-cal-label-legend`), `test_nothing_above_the_grid_by_default` (the filter still renders) and `test_label_in_the_request_only_narrows_with_the_filter` (the grid is still narrowed). `test_legend_without_labels_renders_nothing` and `test_grid_queries_do_not_grow_with_events_for_each_display` already pass; they guard against regressions. The tests changed in Step 1 pass.

- [ ] **Step 4: `grid_context` in `htmx_calendar/rendering.py`**

Read `display = cal_context["cal_options"].label_display` and apply the spec's table (3.4):

| `display` | legend labels (`used_labels`) | `label_keys` passed to the builder, and `cal_selected_labels` |
|---|---|---|
| `none` | not called; `[]` | none |
| `legend` | as today | none |
| `filter` | as today | the request's keys that the legend offers, as today |

Providers are still passed to the builder in every case. Update the docstring: the legend depends on `label_display`, and only `filter` narrows.

- [ ] **Step 5: The templates**

`header_section.html`, line 84 becomes:

```django
{% if cal_label_groups %}{% if cal_options.label_display == "filter" %}{% cal_include "label_filter" %}{% else %}{% cal_include "label_legend" %}{% endif %}{% endif %}
```

New `components/label_legend.html`:

```django
{# Context: cal_label_groups #}
<div data-cal-label-legend
     class="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-gray-200 px-6 py-3 text-sm text-gray-700">
  {% for group, labels in cal_label_groups %}
    <div data-cal-label-group class="flex flex-wrap items-center gap-3">
      <span class="mr-1 font-semibold text-gray-900">{{ group }}</span>
      {% for label in labels %}
        <span data-cal-label="{{ label.key }}"{% if label.css_colour %} style="--cal-event-colour: {{ label.css_colour }}"{% endif %}>{{ label.name }}</span>
      {% endfor %}
    </div>
  {% endfor %}
</div>
```

The grid roots' `hx-include` line stays as it is.

- [ ] **Step 6: Docs**

- `README.md` section 8, first paragraph: what appears above the grid depends on the calendar's `label_display` (section 7): nothing by default; with `legend`, the labels and their colours; with `filter`, the same legend with checkboxes that filter the grid. Keep the sentence on which labels it lists. The second paragraph ("Filtering happens on the server…") applies to `filter` only: say so in its first sentence.
- `README.md` section 6: add `label_legend` and `label_filter` after `header_section` in the list of template names. After the paragraph on the grid roots' `hx-include` line, add: a set replacing `header_section` whole keeps its last line, which includes `label_filter` or `label_legend` as `label_display` says.
- `CHANGELOG.md`, Unreleased → Added, the **Labels** entry: "and a legend above the grid filters it" becomes "and, as each calendar's `label_display` says, a legend above the grid shows their colours or also filters it"; add a line: "`label_legend`, the legend without its filter, as a component a set can replace."
- `CHANGELOG.md`, Upgrading (multi_site), step 6: append: "To show a legend or filter above the grid, renaud's header override must include `label_legend` or `label_filter` as the package's `header_section` does, and the calendar's `label_display` must be set (in the Wagtail snippet, or from `CALENDAR_RULES` for renaud's site)."

- [ ] **Step 7: Run the tests to verify they pass**

Run: `rtk proxy -- .venv/bin/python -m pytest tests/core/test_label_rendering.py tests/core/test_label_filtering.py tests/core/test_visibility_views.py tests/core/test_render_calendar.py -q`
Expected: all pass.

Run: `make test`
Expected: both suites pass.

Run: `make check-sandbox`
Expected: `Sandbox OK` twice (run `make migrate` first if it fails on a missing column).

Run: `make test-matrix`
Expected: every tox environment passes.

- [ ] **Step 8: Commit**

```bash
git add htmx_calendar/rendering.py htmx_calendar/templates/htmx_calendar/components/header_section.html htmx_calendar/templates/htmx_calendar/components/label_legend.html README.md CHANGELOG.md tests/core/test_label_rendering.py tests/core/test_label_filtering.py tests/core/test_visibility_views.py tests/core/test_render_calendar.py
git commit -m "feat: show nothing, a legend or the filter above the grid"
```
