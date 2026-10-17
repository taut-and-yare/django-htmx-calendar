# Extension points, part 3: labels — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Colour-code, list and filter events by label, with the labels supplied by pluggable providers; ship a `categories` provider over `EventCategory`.

**Architecture:** `htmx_calendar/labels.py` holds the `Label` value, the `LabelProvider` interface, the built-in `CategoryProvider`, the provider registry and the helpers that merge and filter across providers. `services.occurrences_for_calendar_between` filters events by the selected label keys before recurrences are expanded, and attaches each event's labels to its occurrences with one `labels_for_events` call per provider. `rendering.grid_context` adds the legend; templates mark events with `data-cal-labels` and `--cal-event-colour`; a `label_filter` component re-fetches the grid through HTMX.

**Tech Stack:** Django 5.2–6.1, htmx 2 (`hx-include` inheritance, `hx-sync`), Wagtail 7.0–8.0 snippets, pytest-django, tox.

**Spec:** `docs/superpowers/specs/2026-10-15-extension-points-design.md`, section 4.3 (labels), 4.8 (`EventCategory` fields), 4.9 (admin, Wagtail, the provider import check), section 5 (label tests). Part 3 of section 8. Parts 1 and 2 are merged on `main`.

## Global Constraints

- `Label` is a frozen dataclass `(key: str, name: str, colour: str | None, group: str)`; `key` is unique within a calendar (e.g. `"category:concert"`), `colour` is `"#rrggbb"` or `None`, `group` is the legend heading.
- `LabelProvider` methods (spec 4.3): `labels(calendar) -> list[Label]`; `labels_for_events(calendar, event_ids) -> dict[int, list[Label]]` in a bounded number of queries, independent of the number of events; `filter_events(calendar, events, keys) -> QuerySet` narrows a queryset of `Event` to those carrying any of `keys` that belong to the provider; optional `form_field(calendar) -> forms.Field | None` (default `None`), `initial(calendar, event)` (default `None`), `save(calendar, event, value)`. Attributes `name` (registry key) and `verbose_name` (editors' menu).
- `CALENDAR_LABEL_PROVIDERS` maps names to dotted class paths; `categories` → `htmx_calendar.labels.CategoryProvider` is always registered (already in `htmx_calendar/options.py` as `BUILTIN_LABEL_PROVIDERS`). The registry name is set on each provider instance as `name`.
- A calendar's providers are its `label_providers` option, in order (`calendar_options(calendar).label_providers`, default `["categories"]`).
- **Filtering semantics:** selected keys are grouped by `Label.group`; OR within a group, AND across groups. Keys no provider of the calendar offers are ignored. Filtering happens on the server before recurrences are expanded.
- **The selected labels travel with every request a grid sends** (prev, next, today, the view switcher, the refresh after a save): the grid root carries `hx-include="#<calendar slug>-label-filter"`, which htmx inherits onto every request sent from inside the grid and which adds the filter form's checked `label` inputs. They are never pushed to the address bar.
- Each event element gets `data-cal-labels="<space-separated keys>"` when it has labels, and `--cal-event-colour: <colour>` (in its `style`) from the first label, in provider order, whose colour is a valid `#rrggbb`. A colour that is not `#rrggbb` is never written into a `style` attribute.
- `label_filter` renders above the grid only when the calendar's providers return at least one label; choosing labels re-fetches the grid with `label=<key>` repeated; label controls use `hx-sync`.
- `event_detail` lists the event's labels. A provider's `form_field` appears in the event form as field `labels_<provider name>`; saving calls the provider's `save`.
- `categories` provider: keys `category:<slug>`; group is the translated string "Category"; labels sort by `EventCategory.order`, then name; editing is a multiple choice of the calendar's categories, saved as the membership's categories.
- `EventCategory` gains `colour` (char 7, blank, validated `#rrggbb`) and `order` (integer, default 0); ordering `["order", "name"]`.
- `Occurrence.categories` is removed; `Occurrence.labels` (tuple of `Label`) replaces it.
- django CMS files (`cms_plugins.py`, `cms_monthly_calendar.html`) are frozen and not changed.
- No taggit provider ships; the README carries a worked example of a host's own provider.
- Test conventions from `CLAUDE.md`: pytest-django fixtures (`rf`, `client`, `settings`, `django_assert_num_queries`), no `override_settings`, imports at module top level, two blank lines between top-level definitions.

## Review Focus

1. **A `label` value in a request that the calendar does not offer** (a stale bookmark, another calendar's key, garbage). It is ignored; when no offered key remains, the grid is unfiltered. Tests: Task 1 `test_unknown_keys_are_ignored`, `test_unknown_keys_do_not_block_known_ones`; Task 2 `test_unknown_keys_do_not_filter`, `test_context_lists_label_groups_and_selection`.
2. **A provider returning a colour that is not `#rrggbb`** (a typo, or text that would inject CSS into a `style` attribute). It is never rendered. Tests: Task 1 `test_css_colour_accepts_only_rrggbb`; Task 3 `test_unsafe_colour_is_not_rendered`.
3. **Navigating after choosing labels** (prev, next, the view switcher, the refresh after saving an event). The filter stays applied. Tests: Task 3 `test_navigation_keeps_the_selected_labels`, `test_legend_refetches_the_grid_it_belongs_to`.
4. **An event in two calendars with different categories.** Each calendar shows only its own. Test: Task 1 `test_labels_for_events_stay_within_the_calendar`.
5. **A form submission naming a category of another calendar.** It is refused, not saved. Test: Task 4 `test_a_category_of_another_calendar_is_refused`.

## Execution notes for this machine

- Run shell commands one at a time; stop at the first failure and report it.
- A shell hook rewrites commands through `rtk`; if pytest output looks wrong, rerun as `rtk proxy .venv/bin/python -m pytest <args>`. `cat` through the hook can fail; read files with the editor's read tool.
- `grep` checks whose expected result is "no output" exit with status 1; that is the passing result.
- `.venv` is Python 3.11 until the owner recreates it: `make test` (core and Wagtail suites) works on it; the six tox environments cover the declared range (`make test-matrix`, about two minutes, output redirected to a file).
- `manage.py` (repo root) commands use `--settings=sandbox.plain.settings`.

## File structure

| Path | Responsibility |
|---|---|
| `htmx_calendar/labels.py` (new) | `Label`, `LabelProvider`, `CategoryProvider`, registry, cross-provider helpers |
| `htmx_calendar/models.py` | `EventCategory.colour`, `.order`, ordering |
| `htmx_calendar/migrations/0014_eventcategory_colour_and_order.py` (new, generated) | Those fields |
| `htmx_calendar/services.py` | `Occurrence.labels`; filtering and labelling in `occurrences_for_calendar_between`; the four context builders pass labels through |
| `htmx_calendar/rendering.py` | Legend context, the grid's own URL |
| `htmx_calendar/views.py` | Grids read `label`; the summary lists labels |
| `htmx_calendar/forms.py` | Provider form fields |
| templates | Event attributes, `label_filter` component, summary labels, label form fields |
| `htmx_calendar/static/htmx_calendar/htmx_calendar.css` | Colour bar and swatches |
| `htmx_calendar/admin.py`, `wagtail_hooks.py`, `checks.py`, `options.py` | Editing surfaces, E004, provider menu labels |
| `tests/core/labels.py` (new) | Providers defined outside the package |
| `tests/core/test_labels.py`, `test_label_filtering.py`, `test_label_rendering.py`, `test_label_form.py` (new) | Tests |

---

### Task 1: Labels, providers and the categories provider

**Files:**
- Create: `htmx_calendar/labels.py`, `tests/core/labels.py`, `tests/core/test_labels.py`
- Modify: `htmx_calendar/models.py` (`EventCategory`)
- Create (generated): `htmx_calendar/migrations/0014_eventcategory_colour_and_order.py`

**Interfaces:**
- Consumes: `calendar_options`, `import_from_setting`, `registered_label_providers` (`htmx_calendar.options`); models `EventCategory`, `EventInCalendar`, `EventInCalendarCategory`.
- Produces, in `htmx_calendar.labels`: `COLOUR` (compiled regex); `Label` (with property `css_colour`); `LabelProvider`; `CategoryProvider`; `get_provider(name) -> LabelProvider | None` (a new instance per call; no cache, no signal); `calendar_providers(calendar, options=None) -> list[LabelProvider]`; `calendar_labels(calendar, providers) -> list[Label]`; `group_labels(labels) -> list[tuple[str, list[Label]]]`; `labels_by_event(calendar, providers, event_ids) -> dict[int, tuple[Label, ...]]`; `narrow_events(calendar, providers, keys, events) -> QuerySet`. In `tests.core.labels`: `InitialProvider`, `UnsafeColourProvider`, `NoteProvider`.

- [ ] **Step 1: Write the test providers and tests**

Create `tests/core/labels.py`:

```python
"""Label providers defined outside the package, for the tests."""

from django import forms
from django.db.models import Q

from htmx_calendar.labels import Label
from htmx_calendar.labels import LabelProvider


class InitialProvider(LabelProvider):
    """Labels each event with the first letter of its title; "A" is green."""

    verbose_name = "Initials"

    def label(self, letter):
        return Label(
            key=f"initial:{letter}",
            name=letter,
            colour="#00aa00" if letter == "A" else None,
            group="Initial",
        )

    def labels(self, calendar):
        titles = calendar.event_memberships.values_list("event__title", flat=True)
        letters = sorted({title[:1].upper() for title in titles if title})
        return [self.label(letter) for letter in letters]

    def labels_for_events(self, calendar, event_ids):
        rows = calendar.event_memberships.filter(event_id__in=event_ids).values_list(
            "event_id",
            "event__title",
        )
        return {
            event_id: [self.label(title[:1].upper())]
            for event_id, title in rows
            if title
        }

    def filter_events(self, calendar, events, keys):
        query = Q()
        for key in keys:
            query |= Q(title__istartswith=key.removeprefix("initial:"))
        return events.filter(query)


class UnsafeColourProvider(InitialProvider):
    """Returns a colour that is not #rrggbb."""

    def label(self, letter):
        return Label(
            key=f"initial:{letter}",
            name=letter,
            colour="red; background: url(https://example.com/x)",
            group="Initial",
        )


class NoteProvider(LabelProvider):
    """Edits a free-text note in the event form and records what it saves."""

    verbose_name = "Notes"
    saved = []  # noqa: RUF012

    def labels(self, calendar):
        return []

    def labels_for_events(self, calendar, event_ids):
        return {}

    def filter_events(self, calendar, events, keys):
        return events

    def form_field(self, calendar):
        return forms.CharField(required=False, label="Note")

    def initial(self, calendar, event):
        return "initial note"

    def save(self, calendar, event, value):
        NoteProvider.saved.append((calendar.pk, event.pk, value))
```

Create `tests/core/test_labels.py`:

```python
import pytest
from django.core.exceptions import ValidationError

from htmx_calendar.labels import CategoryProvider
from htmx_calendar.labels import Label
from htmx_calendar.labels import calendar_providers
from htmx_calendar.labels import get_provider
from htmx_calendar.labels import group_labels
from htmx_calendar.labels import labels_by_event
from htmx_calendar.labels import narrow_events
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from tests.core.helpers import linked_event
from tests.core.labels import InitialProvider

INITIALS = {"initials": "tests.core.labels.InitialProvider"}


def _categorise(calendar, event, *categories):
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(*categories)


def _narrow(calendar, keys):
    events = Event.objects.filter(calendar_memberships__calendar=calendar)
    return set(narrow_events(calendar, calendar_providers(calendar), keys, events))


@pytest.fixture
def concert(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Concert", colour="#ff0000")


@pytest.fixture
def talk(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Talk")


@pytest.fixture
def initials_calendar(calendar, settings):
    settings.CALENDAR_LABEL_PROVIDERS = INITIALS
    calendar.label_providers = ["categories", "initials"]
    calendar.save()
    return calendar


@pytest.fixture
def three_events(initials_calendar, concert, talk, event_factory):
    alpha = linked_event(event_factory, initials_calendar, title="Alpha")
    apple = linked_event(event_factory, initials_calendar, title="Apple")
    beta = linked_event(event_factory, initials_calendar, title="Beta")
    _categorise(initials_calendar, alpha, concert)
    _categorise(initials_calendar, apple, talk)
    _categorise(initials_calendar, beta, concert)
    return alpha, apple, beta


@pytest.mark.django_db
def test_colour_must_be_rrggbb(calendar):
    category = EventCategory(calendar=calendar, name="Bad", slug="bad", colour="red")

    with pytest.raises(ValidationError):
        category.full_clean()


@pytest.mark.django_db
def test_categories_sort_by_order_then_name(calendar):
    EventCategory.objects.create(calendar=calendar, name="Zoo", order=0)
    EventCategory.objects.create(calendar=calendar, name="Bar", order=1)
    EventCategory.objects.create(calendar=calendar, name="Apple", order=0)

    keys = [label.key for label in CategoryProvider().labels(calendar)]

    assert keys == ["category:apple", "category:zoo", "category:bar"]


@pytest.mark.django_db
def test_category_labels(calendar, concert, talk):
    assert CategoryProvider().labels(calendar) == [
        Label(key="category:concert", name="Concert", colour="#ff0000", group="Category"),
        Label(key="category:talk", name="Talk", colour=None, group="Category"),
    ]


@pytest.mark.django_db
def test_labels_for_events_stay_within_the_calendar(calendar, site, concert, event_factory):
    other = Calendar.objects.create(site=site, name="Other", slug="other")
    fair = EventCategory.objects.create(calendar=other, name="Fair")
    show = linked_event(event_factory, calendar, title="Show")
    _categorise(calendar, show, concert)
    EventInCalendar.objects.create(
        event=show,
        calendar=other,
        status=EventInCalendar.Status.PUBLISHED,
    ).categories.add(fair)

    found = CategoryProvider().labels_for_events(calendar, [show.pk])

    assert [label.key for label in found[show.pk]] == ["category:concert"]


@pytest.mark.django_db
@pytest.mark.parametrize("count", [1, 6])
def test_labels_for_events_take_one_query(
    calendar,
    concert,
    event_factory,
    count,
    django_assert_num_queries,
):
    events = [linked_event(event_factory, calendar, title=f"E{i}") for i in range(count)]
    for event in events:
        _categorise(calendar, event, concert)

    with django_assert_num_queries(1):
        found = CategoryProvider().labels_for_events(calendar, [e.pk for e in events])

    assert set(found) == {event.pk for event in events}


@pytest.mark.django_db
def test_filter_events_by_category(calendar, concert, talk, event_factory):
    show = linked_event(event_factory, calendar, title="Show")
    lecture = linked_event(event_factory, calendar, title="Lecture")
    _categorise(calendar, show, concert)
    _categorise(calendar, lecture, talk)

    found = CategoryProvider().filter_events(
        calendar,
        Event.objects.all(),
        ["category:concert"],
    )

    assert list(found) == [show]


def test_unknown_provider_is_none():
    assert get_provider("nope") is None


def test_builtin_provider_is_registered():
    provider = get_provider("categories")

    assert isinstance(provider, CategoryProvider)
    assert provider.name == "categories"


def test_host_provider_is_registered(settings):
    settings.CALENDAR_LABEL_PROVIDERS = INITIALS

    provider = get_provider("initials")

    assert isinstance(provider, InitialProvider)
    assert provider.name == "initials"


@pytest.mark.django_db
def test_calendar_providers_follow_the_calendar_options(calendar, settings):
    settings.CALENDAR_LABEL_PROVIDERS = INITIALS
    calendar.label_providers = ["initials", "categories"]
    calendar.save()

    assert [p.name for p in calendar_providers(calendar)] == ["initials", "categories"]


def test_group_labels_keep_first_appearance_order():
    a = Label("category:a", "A", None, "Category")
    b = Label("initial:B", "B", None, "Initial")
    c = Label("category:c", "C", None, "Category")

    assert group_labels([a, b, c]) == [("Category", [a, c]), ("Initial", [b])]


@pytest.mark.parametrize(
    ("colour", "expected"),
    [
        ("#a1B2c3", "#a1B2c3"),
        (None, None),
        ("red", None),
        ("#fff", None),
        ("#ff0000; x", None),
    ],
)
def test_css_colour_accepts_only_rrggbb(colour, expected):
    assert Label("k", "n", colour, "g").css_colour == expected


@pytest.mark.django_db
def test_keys_in_one_group_combine_with_or(initials_calendar, three_events):
    keys = ["category:concert", "category:talk"]

    assert _narrow(initials_calendar, keys) == set(three_events)


@pytest.mark.django_db
def test_keys_across_groups_combine_with_and(initials_calendar, three_events):
    alpha, _apple, _beta = three_events

    assert _narrow(initials_calendar, ["category:concert", "initial:A"]) == {alpha}


@pytest.mark.django_db
def test_or_within_and(initials_calendar, three_events):
    alpha, _apple, beta = three_events
    keys = ["category:concert", "initial:A", "initial:B"]

    assert _narrow(initials_calendar, keys) == {alpha, beta}


@pytest.mark.django_db
def test_unknown_keys_are_ignored(initials_calendar, three_events):
    keys = ["category:nope", "colour:blue"]

    assert _narrow(initials_calendar, keys) == set(three_events)


@pytest.mark.django_db
def test_unknown_keys_do_not_block_known_ones(initials_calendar, three_events):
    _alpha, _apple, beta = three_events

    assert _narrow(initials_calendar, ["category:nope", "initial:B"]) == {beta}


@pytest.mark.django_db
def test_labels_by_event_merge_providers_in_order(initials_calendar, three_events):
    alpha = three_events[0]

    found = labels_by_event(
        initials_calendar,
        calendar_providers(initials_calendar),
        [alpha.pk],
    )

    assert [label.key for label in found[alpha.pk]] == ["category:concert", "initial:A"]
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_labels.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'htmx_calendar.labels'`.

- [ ] **Step 3: Add the `EventCategory` fields**

In `htmx_calendar/models.py`, add `from django.core.validators import RegexValidator` to the imports (sorted position), and in `EventCategory`, after `slug`, add:

```python
    colour = models.CharField(
        _("colour"),
        max_length=7,
        blank=True,
        validators=[
            RegexValidator(r"^#[0-9a-fA-F]{6}\Z", _("Enter a colour as #rrggbb.")),
        ],
        help_text=_("Optional, as #rrggbb."),
    )
    order = models.IntegerField(_("order"), default=0)
```

and give its `Meta` the line `ordering = ["order", "name"]` above `constraints`.

Run: `.venv/bin/python manage.py makemigrations htmx_calendar --name eventcategory_colour_and_order --settings=sandbox.plain.settings`
Expected: it writes `htmx_calendar/migrations/0014_eventcategory_colour_and_order.py`, listing three operations: change Meta options on eventcategory, add field colour, add field order (the exact wording and symbols vary with the Django version).

Run: `.venv/bin/python manage.py makemigrations --check --dry-run --settings=sandbox.plain.settings`
Expected: `No changes detected`.

- [ ] **Step 4: Write `htmx_calendar/labels.py`**

```python
"""Labels: the categories, tags or any other marks a site puts on events.

The package colours, lists and filters labels; where they come from is up to
the providers registered in ``CALENDAR_LABEL_PROVIDERS``. The built-in
``categories`` provider wraps ``EventCategory``.
"""

import re
from dataclasses import dataclass

from django import forms
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from .models import EventCategory
from .models import EventInCalendar
from .models import EventInCalendarCategory
from .options import calendar_options
from .options import import_from_setting
from .options import registered_label_providers

COLOUR = re.compile(r"#[0-9a-fA-F]{6}")


@dataclass(frozen=True)
class Label:
    """One label of a calendar.

    ``key`` is unique within the calendar (e.g. ``"category:concert"``),
    ``colour`` is ``"#rrggbb"`` or None, ``group`` is the legend heading.
    """

    key: str
    name: str
    colour: str | None
    group: str

    @property
    def css_colour(self):
        """The colour if it is a valid ``#rrggbb``, else None."""
        if self.colour and COLOUR.fullmatch(self.colour):
            return self.colour
        return None


class LabelProvider:
    """Supplies the labels of a calendar.

    Subclass it and register the subclass in ``CALENDAR_LABEL_PROVIDERS``;
    the registry name is set on each instance as ``name``.
    ``labels_for_events`` must answer in a bounded number of queries,
    whatever the number of events. ``filter_events`` narrows a queryset of
    ``Event`` to those carrying any of ``keys`` that belong to this provider.
    ``form_field``, ``initial`` and ``save`` are optional: they let editors
    set the labels in the event form.
    """

    name = ""
    verbose_name = ""

    def labels(self, calendar):
        raise NotImplementedError

    def labels_for_events(self, calendar, event_ids):
        raise NotImplementedError

    def filter_events(self, calendar, events, keys):
        raise NotImplementedError

    def form_field(self, calendar):  # noqa: ARG002
        return None

    def initial(self, calendar, event):  # noqa: ARG002
        return None

    def save(self, calendar, event, value):  # noqa: ARG002
        pass


class _CategoryChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return obj.name


class CategoryProvider(LabelProvider):
    """The calendar's ``EventCategory`` rows, as labels ``category:<slug>``."""

    verbose_name = _("Categories")
    prefix = "category:"

    def _label(self, category):
        return Label(
            key=f"{self.prefix}{category.slug}",
            name=category.name,
            colour=category.colour or None,
            group=gettext("Category"),
        )

    def _categories(self, calendar):
        return EventCategory.objects.filter(calendar=calendar)

    def labels(self, calendar):
        return [self._label(category) for category in self._categories(calendar)]

    def labels_for_events(self, calendar, event_ids):
        links = (
            EventInCalendarCategory.objects.filter(
                membership__calendar=calendar,
                membership__event_id__in=event_ids,
            )
            .select_related("category", "membership")
            .order_by("category__order", "category__name")
        )
        found = {}
        for link in links:
            found.setdefault(link.membership.event_id, []).append(self._label(link.category))
        return found

    def filter_events(self, calendar, events, keys):
        slugs = [key.removeprefix(self.prefix) for key in keys if key.startswith(self.prefix)]
        return events.filter(
            calendar_memberships__calendar=calendar,
            calendar_memberships__categories__slug__in=slugs,
        ).distinct()

    def form_field(self, calendar):
        categories = self._categories(calendar)
        if not categories.exists():
            return None
        return _CategoryChoiceField(
            queryset=categories,
            required=False,
            widget=forms.CheckboxSelectMultiple,
            label=_("Categories"),
        )

    def initial(self, calendar, event):
        return list(
            self._categories(calendar)
            .filter(memberships__event=event)
            .values_list("pk", flat=True),
        )

    def save(self, calendar, event, value):
        membership = EventInCalendar.objects.get(event=event, calendar=calendar)
        membership.categories.set(value)


def get_provider(name):
    """Return a provider instance registered as ``name``, or None.

    Providers are cheap to create, so each call makes a new one: there is no
    cache to keep in step with the settings.
    """
    path = registered_label_providers().get(name)
    if path is None:
        return None
    provider = import_from_setting(path)()
    provider.name = name
    return provider


def calendar_providers(calendar, options=None):
    """Return the providers ``calendar`` uses, in order."""
    options = options or calendar_options(calendar)
    providers = (get_provider(name) for name in options.label_providers)
    return [provider for provider in providers if provider is not None]


def calendar_labels(calendar, providers):
    """Return every label the providers offer for ``calendar``, in order."""
    return [label for provider in providers for label in provider.labels(calendar)]


def group_labels(labels):
    """Return ``[(group, [label, …]), …]``, groups in order of first appearance."""
    groups = {}
    for label in labels:
        groups.setdefault(label.group, []).append(label)
    return list(groups.items())


def labels_by_event(calendar, providers, event_ids):
    """Return ``{event_id: (label, …)}``, one ``labels_for_events`` call per provider."""
    found = {}
    for provider in providers:
        for event_id, labels in provider.labels_for_events(calendar, event_ids).items():
            found.setdefault(event_id, []).extend(labels)
    return {event_id: tuple(labels) for event_id, labels in found.items()}


def narrow_events(calendar, providers, keys, events):
    """Narrow ``events`` (a queryset of ``Event``) to those matching ``keys``.

    Keys are grouped by their label's group: OR within a group, AND across
    groups. Keys no provider offers are ignored; when none is left,
    ``events`` is returned unchanged.
    """
    selected = set(keys)
    groups = {}
    for provider in providers:
        for label in provider.labels(calendar):
            if label.key in selected:
                groups.setdefault(label.group, {}).setdefault(provider, []).append(label.key)
    for keys_by_provider in groups.values():
        matching = set()
        for provider, provider_keys in keys_by_provider.items():
            found = provider.filter_events(calendar, events, provider_keys)
            matching.update(found.values_list("pk", flat=True))
        events = events.filter(pk__in=matching)
    return events
```

- [ ] **Step 5: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_labels.py -q`
Expected: 23 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 6: Commit**

```bash
git add htmx_calendar/labels.py htmx_calendar/models.py htmx_calendar/migrations/0014_eventcategory_colour_and_order.py tests/core/labels.py tests/core/test_labels.py
git commit -m "feat: labels, label providers and the categories provider"
```

---

### Task 2: Labels on occurrences, filtering, and the legend's context

**Files:**
- Create: `tests/core/test_label_filtering.py`
- Modify: `htmx_calendar/services.py`, `htmx_calendar/rendering.py`, `htmx_calendar/views.py` (`_render_grid`), `tests/core/test_services.py` (one assertion)

**Interfaces:**
- Consumes: `calendar_providers`, `calendar_labels`, `group_labels`, `labels_by_event`, `narrow_events`, `Label` (Task 1); `tests.core.labels.InitialProvider` (Task 1).
- Produces: `Occurrence.labels: tuple[Label, ...]`, properties `Occurrence.label_keys -> str` and `Occurrence.colour -> str | None`; `occurrences_for_calendar_between(calendar, start, end, *, include_statuses=None, label_keys=None, providers=None)`; `occurrences_for_membership_between(..., overrides_map=None, labels=())`; the four `get_*_context` functions gain keyword parameters `label_keys=None, providers=None`; `rendering.GRID_URL_ARGUMENTS`, `rendering.grid_url(calendar, mode, ctx) -> str`; `rendering.grid_context(request, calendar, mode, cal_context, label_keys=(), **date_kwargs)` adds `cal_label_groups` (`[(group, [Label, …]), …]`), `cal_selected_labels` (set of offered keys among `label_keys`) and `cal_grid_url`. Grid views read `request.GET.getlist("label")`.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_label_filtering.py`:

```python
from datetime import date
from datetime import datetime

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.labels import Label
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from htmx_calendar.services import bounds_from_day_range
from htmx_calendar.services import occurrences_for_calendar_between
from tests.core.helpers import linked_event

FRAGMENT = {"HTTP_HX_REQUEST": "true"}
INITIALS = {"initials": "tests.core.labels.InitialProvider"}


def _event(event_factory, calendar, title, hour, *categories):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(2026, 3, 10, hour, 0), tz)  # noqa: DTZ001
    event = linked_event(event_factory, calendar, title=title, dtstart=start)
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(*categories)
    return event


def _occurrences(calendar, label_keys=None):
    start, end = bounds_from_day_range(date(2026, 3, 10), date(2026, 3, 11))
    return occurrences_for_calendar_between(
        calendar,
        start,
        end,
        include_statuses={EventInCalendar.Status.PUBLISHED},
        label_keys=label_keys,
    )


def _titles(calendar, label_keys=None):
    return [occurrence.title for occurrence in _occurrences(calendar, label_keys)]


def _monthly(calendar, query=""):
    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": calendar.slug, "year": 2026, "month": 3},
    )
    return url + query


@pytest.fixture
def concert(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Concert", colour="#ff0000")


@pytest.fixture
def talk(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Talk")


@pytest.fixture
def day(calendar, concert, talk, event_factory, settings):
    """10 March 2026: Alpha (concert), Apple (talk), Beta (concert)."""
    settings.CALENDAR_LABEL_PROVIDERS = INITIALS
    calendar.label_providers = ["categories", "initials"]
    calendar.save()
    _event(event_factory, calendar, "Alpha", 9, concert)
    _event(event_factory, calendar, "Apple", 11, talk)
    _event(event_factory, calendar, "Beta", 14, concert)
    return calendar


@pytest.mark.django_db
def test_occurrences_carry_their_labels(day):
    alpha = _occurrences(day)[0]

    assert alpha.labels == (
        Label("category:concert", "Concert", "#ff0000", "Category"),
        Label("initial:A", "A", "#00aa00", "Initial"),
    )
    assert alpha.label_keys == "category:concert initial:A"
    assert alpha.colour == "#ff0000"


@pytest.mark.django_db
def test_occurrence_colour_skips_uncoloured_labels(day):
    apple = _occurrences(day)[1]

    assert apple.colour == "#00aa00"


@pytest.mark.django_db
def test_no_keys_no_filter(day):
    assert _titles(day) == ["Alpha", "Apple", "Beta"]


@pytest.mark.django_db
def test_keys_in_one_group_combine_with_or(day):
    keys = ["category:concert", "category:talk"]

    assert _titles(day, keys) == ["Alpha", "Apple", "Beta"]


@pytest.mark.django_db
def test_keys_across_groups_combine_with_and(day):
    assert _titles(day, ["category:concert", "initial:B"]) == ["Beta"]


@pytest.mark.django_db
def test_unknown_keys_do_not_filter(day):
    assert _titles(day, ["category:nope"]) == ["Alpha", "Apple", "Beta"]


@pytest.mark.django_db
def test_label_queries_do_not_grow_with_events(day, concert, talk, event_factory):
    with CaptureQueriesContext(connection) as few:
        _titles(day, [])
    _event(event_factory, day, "Bravo", 15, concert)
    _event(event_factory, day, "Cello", 16, talk)
    _event(event_factory, day, "Delta", 17, concert)

    with CaptureQueriesContext(connection) as many:
        _titles(day, [])

    assert len(many) == len(few)


@pytest.mark.django_db
def test_monthly_fragment_filters_by_label(client, day):
    body = client.get(_monthly(day, "?label=category:talk"), **FRAGMENT).content.decode()

    assert "Apple" in body
    assert "Alpha" not in body
    assert "Beta" not in body


@pytest.mark.django_db
def test_weekly_fragment_filters_by_label(client, day):
    url = reverse(
        "htmx_calendar:weekly",
        kwargs={"calendar_slug": day.slug, "year": 2026, "week": 11},
    )

    body = client.get(url + "?label=initial:B", **FRAGMENT).content.decode()

    assert "Beta" in body
    assert "Alpha" not in body


@pytest.mark.django_db
def test_context_lists_label_groups_and_selection(client, day):
    query = "?label=category:talk&label=bogus"

    response = client.get(_monthly(day, query), **FRAGMENT)

    groups = [
        (group, [label.key for label in labels])
        for group, labels in response.context["cal_label_groups"]
    ]
    assert groups == [
        ("Category", ["category:concert", "category:talk"]),
        ("Initial", ["initial:A", "initial:B"]),
    ]
    assert response.context["cal_selected_labels"] == {"category:talk"}
    assert response.context["cal_grid_url"] == _monthly(day)
```

In `tests/core/test_services.py`, test `test_occurrences_one_off_event_attaches_categories_and_duration`: replace the line `assert set(occ.categories) == {cat}` with

```python
    assert occ.labels == (
        Label(key="category:concert", name="Concert", colour=None, group="Category"),
    )
```

and add `from htmx_calendar.labels import Label` to that file's imports (sorted position).

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_label_filtering.py tests/core/test_services.py -q`
Expected: the 10 tests of `test_label_filtering.py` fail (`TypeError: … unexpected keyword argument 'label_keys'` for the service tests; label text or `KeyError: 'cal_label_groups'` for the view tests); in `test_services.py` only `test_occurrences_one_off_event_attaches_categories_and_duration` fails (`AttributeError: … 'labels'`).

- [ ] **Step 3: Labels on occurrences and filtering in `services.py`**

In `htmx_calendar/services.py`:

Add the imports (sorted position, one per line):

```python
from .labels import Label
from .labels import calendar_providers
from .labels import labels_by_event
from .labels import narrow_events
```

Replace the `Occurrence` dataclass with:

```python
@dataclass(frozen=True)
class Occurrence:
    """A concrete occurrence window for display/querying.

    Attributes:
        event: The source Event.
        membership: The EventInCalendar membership that scoped this occurrence.
        start/end: Concrete aware datetimes for this instance.
        status: Workflow status from the membership.
        title/location: Convenience display fields after applying overrides.
        override: The override applied to this occurrence, if any.
        labels: The event's labels in this calendar, from the calendar's label
            providers, in provider order.
    """

    event: Event
    membership: EventInCalendar
    start: datetime
    end: datetime

    status: str

    title: str
    location: str

    override: EventOccurrenceOverride | None = None
    labels: tuple[Label, ...] = ()

    @property
    def label_keys(self):
        """The labels' keys, space-separated, for ``data-cal-labels``."""
        return " ".join(label.key for label in self.labels)

    @property
    def colour(self):
        """The first valid ``#rrggbb`` colour among the labels, or None."""
        return next(
            (label.css_colour for label in self.labels if label.css_colour),
            None,
        )
```

Remove the `Sequence` import if nothing else uses it, and in the module docstring change "per-calendar status and categories" (line 8) to "per-calendar status and categories (shown as labels)".

In `occurrences_for_membership_between`: add the keyword parameter `labels: tuple[Label, ...] = (),` after `overrides_map`; delete the line `cats = tuple(membership.categories.all())`; in the `Occurrence(...)` call replace `categories=cats,` by `labels=labels,`.

Replace `occurrences_for_calendar_between` with:

```python
def occurrences_for_calendar_between(
    calendar: Calendar,
    start: datetime,
    end: datetime,
    *,
    include_statuses: set[str] | None = None,
    label_keys: list[str] | None = None,
    providers: list | None = None,
) -> list[Occurrence]:
    """Return all occurrences for a calendar within [start, end).

    Args:
        calendar: Calendar to expand.
        start/end: Aware datetimes defining the window.
        include_statuses: If provided, only memberships with these statuses are
            included.
        label_keys: If provided, only events carrying the selected labels: OR
            within a label group, AND across groups. Keys the calendar's
            providers do not offer are ignored.
        providers: The label providers to use; defaults to the calendar's.

    Returns:
        List of Occurrence objects sorted by start, each with its labels.
    """
    if providers is None:
        providers = calendar_providers(calendar)

    memberships = calendar.event_memberships.select_related("event").all()

    if include_statuses is not None:
        memberships = memberships.filter(status__in=include_statuses)

    if label_keys:
        events = Event.objects.filter(calendar_memberships__calendar=calendar)
        memberships = memberships.filter(
            event__in=narrow_events(calendar, providers, label_keys, events),
        )

    membership_list = list(memberships)
    if not membership_list:
        return []

    event_ids = {m.event_id for m in membership_list}
    overrides = _overrides_for_events_between(event_ids, start, end)
    ov_map = _overrides_map(overrides)
    labels = labels_by_event(calendar, providers, event_ids)

    out: list[Occurrence] = []
    for m in membership_list:
        out.extend(
            occurrences_for_membership_between(
                m,
                start,
                end,
                overrides_map=ov_map,
                labels=labels.get(m.event_id, ()),
            ),
        )

    out.sort(key=lambda o: o.start)
    return out
```

In each of `get_monthly_context`, `get_yearly_context`, `get_daily_context` and `get_weekly_context`: add the parameters `label_keys: list[str] | None = None,` and `providers: list | None = None,` after `statuses`, and pass `label_keys=label_keys,` and `providers=providers,` to its `occurrences_for_calendar_between(...)` call, after `include_statuses=...`.

Run: `grep -n "categor" htmx_calendar/services.py`
Expected: one line, the module docstring's "(shown as labels)".

- [ ] **Step 4: The legend's context in `rendering.py` and the view**

In `htmx_calendar/rendering.py`, add the imports (sorted position):

```python
from django.urls import reverse

from .labels import calendar_labels
from .labels import calendar_providers
from .labels import group_labels
```

add after `CONTEXT_BUILDERS`:

```python
GRID_URL_ARGUMENTS = {
    "daily": ("year", "month", "day"),
    "weekly": ("year", "week"),
    "monthly": ("year", "month"),
    "yearly": ("year",),
}


def grid_url(calendar, mode, ctx):
    """Return the URL of the grid ``ctx`` shows, for the label filter."""
    kwargs = {name: ctx[name] for name in GRID_URL_ARGUMENTS[mode]}
    return reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **kwargs},
    )
```

and replace `grid_context` with:

```python
def grid_context(request, calendar, mode, cal_context, label_keys=(), **date_kwargs):
    """Return the full context for one of the four grids.

    ``cal_context`` is what :func:`embed_context` returned for ``calendar``;
    ``label_keys`` are the selected labels (a request's ``label`` values).
    """
    providers = calendar_providers(calendar, cal_context["cal_options"])
    ctx = CONTEXT_BUILDERS[mode](
        calendar,
        statuses=visible_statuses(request.user, calendar),
        label_keys=list(label_keys),
        providers=providers,
        **date_kwargs,
    )
    ctx.update(cal_context)
    labels = calendar_labels(calendar, providers)
    offered = {label.key for label in labels}
    ctx["cal_label_groups"] = group_labels(labels)
    ctx["cal_selected_labels"] = {key for key in label_keys if key in offered}
    ctx["cal_grid_url"] = grid_url(calendar, mode, ctx)
    return ctx
```

In `htmx_calendar/views.py`, `_render_grid`: the `grid_context(...)` call becomes

```python
    ctx = grid_context(
        request,
        calendar,
        mode,
        cal_context,
        label_keys=request.GET.getlist("label"),
        **date_kwargs,
    )
```

- [ ] **Step 5: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_label_filtering.py tests/core/test_services.py -q`
Expected: all pass.

Run: `make test`
Expected: both suites pass.

Run: `make test-cms`
Expected: `2 passed` (the frozen django CMS plugin calls `get_monthly_context` without the new arguments).

- [ ] **Step 6: Commit**

```bash
git add htmx_calendar/services.py htmx_calendar/rendering.py htmx_calendar/views.py tests/core/test_label_filtering.py tests/core/test_services.py
git commit -m "feat: occurrences carry labels; grids filter by label"
```

---

### Task 3: Render labels — event marks, the legend and filter, the summary

**Files:**
- Create: `htmx_calendar/templates/htmx_calendar/components/label_filter.html`, `tests/core/test_label_rendering.py`
- Modify: `htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html`, `weekly_grid.html`, `daily_grid.html`, `monthly_grid.html`, `yearly_grid.html`, `header_section.html`, `htmx_calendar/templates/htmx_calendar/event_detail.html`, `htmx_calendar/views.py` (`event_detail_view`), `htmx_calendar/static/htmx_calendar/htmx_calendar.css`

**Interfaces:**
- Consumes: `Occurrence.labels`, `.label_keys`, `.colour`; context `cal_label_groups`, `cal_selected_labels`, `cal_grid_url` (Task 2); `Label.css_colour`, `calendar_providers`, `labels_by_event` (Task 1); `tests.core.labels.UnsafeColourProvider` (Task 1); `{% cal_include %}` and the grid roots' `{% if cal_embed_vals %}hx-vals=…{% endif %}` line (part 2).
- Produces: component `label_filter` (form `id="<slug>-label-filter"`, `data-cal-label-filter`); grid roots carry `hx-include="#<slug>-label-filter"`; summary context `event_labels`; CSS for `[data-cal-labels]` and `[data-cal-label]`.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_label_rendering.py`:

```python
import re
from datetime import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from tests.core.helpers import event_url
from tests.core.helpers import linked_event

FRAGMENT = {"HTTP_HX_REQUEST": "true"}
GRID_KWARGS = {
    "monthly": {"year": 2026, "month": 3},
    "weekly": {"year": 2026, "week": 11},
    "daily": {"year": 2026, "month": 3, "day": 10},
    "yearly": {"year": 2026},
}


def _url(calendar, mode):
    return reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **GRID_KWARGS[mode]},
    )


def _grid(client, calendar, mode, query=""):
    return client.get(_url(calendar, mode) + query, **FRAGMENT).content.decode()


def _march_10(event_factory, calendar, title):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(2026, 3, 10, 10, 0), tz)  # noqa: DTZ001
    return linked_event(event_factory, calendar, title=title, dtstart=start)


@pytest.fixture
def concert(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Concert", colour="#ff0000")


@pytest.fixture
def show(calendar, concert, event_factory):
    event = _march_10(event_factory, calendar, "Show")
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(concert)
    return event


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily"])
def test_event_elements_carry_labels_and_colour(client, calendar, show, mode):
    body = _grid(client, calendar, mode)

    assert 'data-cal-labels="category:concert"' in body
    assert "--cal-event-colour: #ff0000" in body


@pytest.mark.django_db
def test_no_legend_without_labels(client, calendar):
    assert "data-cal-label-filter" not in _grid(client, calendar, "monthly")


@pytest.mark.django_db
def test_legend_lists_the_labels(client, calendar, show):
    body = _grid(client, calendar, "monthly")

    assert "data-cal-label-filter" in body
    assert 'value="category:concert"' in body
    assert 'data-cal-label="category:concert" style="--cal-event-colour: #ff0000"' in body


@pytest.mark.django_db
def test_legend_checks_the_selected_labels(client, calendar, show):
    body = _grid(client, calendar, "monthly", "?label=category:concert")

    assert 'value="category:concert" checked' in body


@pytest.mark.django_db
def test_legend_refetches_the_grid_it_belongs_to(client, calendar, show):
    body = _grid(client, calendar, "weekly")

    form = re.search(r"<form[^>]*data-cal-label-filter[^>]*>", body).group(0)
    assert f'id="{calendar.slug}-label-filter"' in form
    assert f'hx-get="{_url(calendar, "weekly")}"' in form
    assert f'hx-target="#{calendar.slug}-weekly-grid"' in form
    assert 'hx-trigger="change"' in form
    assert 'hx-sync="this:replace"' in form


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["monthly", "weekly", "daily", "yearly"])
def test_navigation_keeps_the_selected_labels(client, calendar, show, mode):
    body = _grid(client, calendar, mode)

    root = re.search(r'<div id="[^"]+-grid"[^>]*>', body).group(0)
    assert f'hx-include="#{calendar.slug}-label-filter"' in root


@pytest.mark.django_db
def test_unsafe_colour_is_not_rendered(client, calendar, event_factory, settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"unsafe": "tests.core.labels.UnsafeColourProvider"}
    calendar.label_providers = ["unsafe"]
    calendar.save()
    _march_10(event_factory, calendar, "Alpha")

    body = _grid(client, calendar, "monthly")

    assert 'data-cal-labels="initial:A"' in body
    assert "url(" not in body
    assert "--cal-event-colour" not in body


@pytest.mark.django_db
def test_event_summary_lists_labels(client, calendar, show):
    body = client.get(event_url("event_detail", calendar, show)).content.decode()

    assert 'data-cal-label="category:concert"' in body
    assert "Concert" in body
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_label_rendering.py -q`
Expected: 12 failed, 1 passed (`test_no_legend_without_labels` already holds and guards the change).

- [ ] **Step 3: Mark the event elements**

- `components/monthly_day_events.html`, the `<li …>` line becomes:

```django
    <li{% if e.status != "published" %} data-cal-status="{{ e.status }}"{% endif %}{% if e.labels %} data-cal-labels="{{ e.label_keys }}"{% endif %}{% if e.colour %} style="--cal-event-colour: {{ e.colour }}"{% endif %}>
```

- `components/weekly_grid.html` and `components/daily_grid.html`, in each of the two event `<a …>` elements (the cluster one, looping `ev`, and the fallback one, looping `seg`):
  - after its `{% if ….occ.status != "published" %}data-cal-status=…{% endif %}` line, add a line with the same indentation: `{% if ev.occ.labels %}data-cal-labels="{{ ev.occ.label_keys }}"{% endif %}` (with `seg` instead of `ev` in the fallback element);
  - cluster element (`ev`): its `style="top: {{ ev.top_pct }}%;` line becomes `style="{% if ev.occ.colour %}--cal-event-colour: {{ ev.occ.colour }}; {% endif %}top: {{ ev.top_pct }}%;`;
  - fallback element (`seg`, which has no `style`): add, after the `data-cal-labels` line, a line `{% if seg.occ.colour %}style="--cal-event-colour: {{ seg.occ.colour }}"{% endif %}`.

Run: `grep -c "data-cal-labels" htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html htmx_calendar/templates/htmx_calendar/components/weekly_grid.html htmx_calendar/templates/htmx_calendar/components/daily_grid.html`
Expected: `1`, `2`, `2`.

- [ ] **Step 4: The legend and filter**

Create `htmx_calendar/templates/htmx_calendar/components/label_filter.html`:

```django
{# Context: cal_label_groups, cal_selected_labels, cal_grid_url, calendar, view_mode #}
<form id="{{ calendar.slug }}-label-filter"
      data-cal-label-filter
      hx-get="{{ cal_grid_url }}"
      hx-trigger="change"
      hx-target="#{{ calendar.slug }}-{{ view_mode }}-grid"
      hx-swap="outerHTML"
      hx-sync="this:replace"
      class="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-gray-200 px-6 py-3 text-sm text-gray-700">
  {% for group, labels in cal_label_groups %}
    <fieldset data-cal-label-group class="flex flex-wrap items-center gap-3">
      <legend class="float-left mr-1 font-semibold text-gray-900">{{ group }}</legend>
      {% for label in labels %}
        <label class="inline-flex items-center gap-1.5">
          <input type="checkbox" name="label" value="{{ label.key }}"{% if label.key in cal_selected_labels %} checked{% endif %}>
          <span data-cal-label="{{ label.key }}"{% if label.css_colour %} style="--cal-event-colour: {{ label.css_colour }}"{% endif %}>{{ label.name }}</span>
        </label>
      {% endfor %}
    </fieldset>
  {% endfor %}
</form>
```

In `components/header_section.html`, after the final `</header>` line, add:

```django
{% if cal_label_groups %}{% cal_include "label_filter" %}{% endif %}
```

In each of `components/monthly_grid.html`, `weekly_grid.html`, `daily_grid.html` and `yearly_grid.html`, insert on the line before the root's `{% if cal_embed_vals %}hx-vals="{{ cal_embed_vals }}"{% endif %}` line, with the same indentation:

```django
hx-include="#{{ calendar.slug }}-label-filter"
```

Run: `grep -c 'hx-include="#{{ calendar.slug }}-label-filter"' htmx_calendar/templates/htmx_calendar/components/monthly_grid.html htmx_calendar/templates/htmx_calendar/components/weekly_grid.html htmx_calendar/templates/htmx_calendar/components/daily_grid.html htmx_calendar/templates/htmx_calendar/components/yearly_grid.html`
Expected: `1` for each file.

- [ ] **Step 5: The summary lists labels**

In `htmx_calendar/views.py`, add the imports (sorted position):

```python
from .labels import calendar_providers
from .labels import labels_by_event
```

In `event_detail_view`, after the existing `cal_context = embed_context(calendar, embed_from_request(request))` line, add

```python
    providers = calendar_providers(calendar, cal_context["cal_options"])
```

and add to its template context, after `"can_edit": …`:

```python
            "event_labels": labels_by_event(calendar, providers, [event.pk]).get(
                event.pk,
                (),
            ),
```

In `event_detail.html`, after the line `{% if event.location %}<p>{{ event.location }}</p>{% endif %}`, add:

```django
    {% if event_labels %}
      <ul data-cal-event-labels class="flex flex-wrap gap-3">
        {% for label in event_labels %}
          <li data-cal-label="{{ label.key }}"{% if label.css_colour %} style="--cal-event-colour: {{ label.css_colour }}"{% endif %}>{{ label.name }}</li>
        {% endfor %}
      </ul>
    {% endif %}
```

- [ ] **Step 6: The stylesheet**

Append to `htmx_calendar/static/htmx_calendar/htmx_calendar.css`:

```css
/* Events with a coloured label: a bar on the event's leading edge. */
[data-cal-labels] {
  box-shadow: inset 3px 0 0 var(--cal-event-colour, transparent);
}

/* A label's swatch, in the legend and the event summary. */
[data-cal-label]::before {
  content: "";
  display: inline-block;
  width: 0.625rem;
  height: 0.625rem;
  margin-inline-end: 0.375rem;
  border-radius: 9999px;
  background: var(--cal-event-colour, #9ca3af);
  vertical-align: middle;
}
```

- [ ] **Step 7: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_label_rendering.py -q`
Expected: 13 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 8: Commit**

```bash
git add -A htmx_calendar tests
git commit -m "feat: render labels, the label filter and the summary's labels"
```

---

### Task 4: Edit labels in the event form

**Files:**
- Create: `tests/core/test_label_form.py`
- Modify: `htmx_calendar/forms.py`, `htmx_calendar/templates/htmx_calendar/components/event_form_fields.html`, `htmx_calendar/templates/htmx_calendar/components/form_field.html`, `htmx_calendar/static/htmx_calendar/htmx_calendar.css`

**Interfaces:**
- Consumes: `calendar_providers` and the providers' `form_field`, `initial`, `save` (Task 1); `CategoryProvider` (field label "Categories", choices labelled by category name); `tests.core.labels.NoteProvider` (Task 1); helpers `one_off_data`, `post_add_event`, `linked_event`, `event_url` (`tests/core/helpers.py`).
- Produces: `AddEventForm.label_providers` (dict field name → provider), property `AddEventForm.label_fields` (bound fields, in provider order); fields named `labels_<provider name>`; `form_field.html` renders a `checkboxselectmultiple` widget as a fieldset with `data-cal-field-type="checkboxes"`.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_label_form.py`:

```python
from http import HTTPStatus

import pytest
from django.urls import reverse

from htmx_calendar.forms import AddEventForm
from htmx_calendar.models import Calendar
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import post_add_event
from tests.core.labels import NoteProvider


@pytest.fixture
def concert(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Concert")


@pytest.fixture
def talk(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Talk")


@pytest.fixture
def note_calendar(calendar, settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"notes": "tests.core.labels.NoteProvider"}
    calendar.label_providers = ["notes"]
    calendar.save()
    NoteProvider.saved.clear()
    return calendar


@pytest.mark.django_db
def test_no_label_field_without_categories(calendar):
    assert "labels_categories" not in AddEventForm(calendar=calendar).fields


@pytest.mark.django_db
def test_form_offers_the_calendars_categories_by_name(calendar, concert, talk, site):
    other = Calendar.objects.create(site=site, name="Other", slug="other")
    EventCategory.objects.create(calendar=other, name="Fair")

    field = AddEventForm(calendar=calendar).fields["labels_categories"]

    assert [label for _value, label in field.choices] == ["Concert", "Talk"]


@pytest.mark.django_db
def test_adding_an_event_saves_its_categories(client, staff_user, calendar, concert, talk):
    client.force_login(staff_user)

    post_add_event(
        client,
        calendar,
        {**one_off_data("Show"), "labels_categories": [concert.pk]},
    )

    membership = EventInCalendar.objects.get(calendar=calendar, event__title="Show")
    assert list(membership.categories.all()) == [concert]


@pytest.mark.django_db
def test_a_category_of_another_calendar_is_refused(client, staff_user, calendar, concert, site):
    other = Calendar.objects.create(site=site, name="Other", slug="other")
    fair = EventCategory.objects.create(calendar=other, name="Fair")
    client.force_login(staff_user)

    response = post_add_event(
        client,
        calendar,
        {**one_off_data("Show"), "labels_categories": [fair.pk]},
    )

    assert response.status_code == HTTPStatus.OK
    assert not EventInCalendar.objects.filter(event__title="Show").exists()


@pytest.mark.django_db
def test_edit_form_starts_with_the_events_categories(calendar, concert, talk, event_factory):
    event = linked_event(event_factory, calendar, title="Show")
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(talk)

    form = AddEventForm(instance=event, calendar=calendar)

    assert list(form["labels_categories"].value()) == [talk.pk]


@pytest.mark.django_db
def test_editing_an_event_replaces_its_categories(
    client,
    staff_user,
    calendar,
    concert,
    talk,
    event_factory,
):
    event = linked_event(event_factory, calendar, title="Show")
    membership = EventInCalendar.objects.get(calendar=calendar, event=event)
    membership.categories.add(talk)
    client.force_login(staff_user)

    client.post(
        event_url("edit_event", calendar, event),
        data={**one_off_data("Show"), "labels_categories": [concert.pk]},
    )

    assert list(membership.categories.all()) == [concert]


@pytest.mark.django_db
def test_the_form_renders_the_category_checkboxes(client, staff_user, calendar, concert):
    client.force_login(staff_user)
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})

    body = client.get(url).content.decode()

    assert 'name="labels_categories"' in body
    assert 'data-cal-field-type="checkboxes"' in body


@pytest.mark.django_db
def test_a_host_provider_edits_through_its_interface(
    client,
    staff_user,
    note_calendar,
    event_factory,
):
    event = linked_event(event_factory, note_calendar, title="Show")
    form = AddEventForm(instance=event, calendar=note_calendar)
    assert form["labels_notes"].value() == "initial note"
    client.force_login(staff_user)

    client.post(
        event_url("edit_event", note_calendar, event),
        data={**one_off_data("Show"), "labels_notes": "hello"},
    )

    assert NoteProvider.saved == [(note_calendar.pk, event.pk, "hello")]
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_label_form.py -q`
Expected: 7 failed, 1 passed (`test_no_label_field_without_categories` already holds and guards the change).

- [ ] **Step 3: Provider fields in `AddEventForm`**

In `htmx_calendar/forms.py`, add the import (sorted position) `from .labels import calendar_providers`, and replace `__init__` with:

```python
    def __init__(self, *args, calendar: Calendar, **kwargs):
        super().__init__(*args, **kwargs)
        self.calendar = calendar
        self.label_providers = {}
        for provider in calendar_providers(calendar):
            field = provider.form_field(calendar)
            if field is None:
                continue
            name = f"labels_{provider.name}"
            self.fields[name] = field
            self.label_providers[name] = provider
            if self.instance.pk is not None:
                self.initial[name] = provider.initial(calendar, self.instance)

    @property
    def label_fields(self):
        """The label providers' bound fields, in provider order."""
        return [self[name] for name in self.label_providers]
```

In `save`, inside `if commit:`, after the `EventInCalendar.objects.get_or_create(...)` call, add:

```python
            for name, provider in self.label_providers.items():
                provider.save(self.calendar, instance, self.cleaned_data.get(name))
```

and add to the class docstring's list: `- Label providers that offer a form field add it as \`\`labels_<provider name>\`\`; saving calls the provider's \`\`save\`\``.

- [ ] **Step 4: Lay out the fields**

In `components/event_form_fields.html`, inside the second `<div data-cal-hide-if-unavail>`, after the `{% cal_include "form_field" field=form.photo %}` line, add:

```django
  {% for field in form.label_fields %}
    {% cal_include "form_field" field=field %}
  {% endfor %}
```

In `components/form_field.html`, the line `{% elif field.widget_type == "radioselect" %}` becomes `{% elif field.widget_type == "radioselect" or field.widget_type == "checkboxselectmultiple" %}`, and in that branch `data-cal-field-type="radio"` becomes `data-cal-field-type="{% if field.widget_type == 'radioselect' %}radio{% else %}checkboxes{% endif %}"`.

In `htmx_calendar/static/htmx_calendar/htmx_calendar.css`, the selector `[data-cal-event-form] [data-cal-field-type="radio"] label {` becomes:

```css
[data-cal-event-form] [data-cal-field-type="radio"] label,
[data-cal-event-form] [data-cal-field-type="checkboxes"] label {
```

- [ ] **Step 5: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_label_form.py tests/core/test_event_form_rendering.py -q`
Expected: all pass.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 6: Commit**

```bash
git add -A htmx_calendar tests
git commit -m "feat: edit an event's labels in the event form"
```

---

### Task 5: Categories in the Django admin and Wagtail; the provider check and menu

**Files:**
- Modify: `htmx_calendar/admin.py`, `htmx_calendar/wagtail_hooks.py`, `htmx_calendar/checks.py`, `htmx_calendar/options.py` (`label_provider_choices`), `tests/core/test_admin.py`, `tests/core/test_checks.py`, `tests/core/test_options.py`, `tests/integration/wagtail/test_wagtail.py`

**Interfaces:**
- Consumes: `LabelProvider` (Task 1); `tests.core.labels.InitialProvider` (verbose name "Initials").
- Produces: `EventCategoryAdmin`; `EventCategorySnippetViewSet` (queryset filtered by `request.site`); system check `htmx_calendar.E004`; `label_provider_choices()` returns `(name, verbose_name or name)`.

- [ ] **Step 1: Write the tests**

Append to `tests/core/test_checks.py`:

```python
def test_label_provider_that_cannot_be_imported(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"tags": "htmx_calendar.nowhere.TagProvider"}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E004"]


def test_label_provider_that_is_not_a_provider(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"tags": "htmx_calendar.options.CalendarOptions"}

    assert _ids(check_calendar_settings()) == ["htmx_calendar.E004"]


def test_valid_label_provider(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"initials": "tests.core.labels.InitialProvider"}

    assert check_calendar_settings() == []
```

Append to `tests/core/test_options.py` (add `from htmx_calendar.options import label_provider_choices` to its imports if absent):

```python
def test_provider_menu_shows_verbose_names(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"initials": "tests.core.labels.InitialProvider"}

    assert label_provider_choices() == [("categories", "Categories"), ("initials", "Initials")]


def test_provider_menu_falls_back_to_the_name(settings):
    settings.CALENDAR_LABEL_PROVIDERS = {"tags": "htmx_calendar.nowhere.TagProvider"}

    assert ("tags", "tags") in label_provider_choices()
```

Append to `tests/core/test_admin.py` (add `from htmx_calendar.models import EventCategory` to its imports):

```python
def test_categories_are_in_the_admin():
    model_admin = admin.site._registry[EventCategory]  # noqa: SLF001

    assert list(model_admin.list_display) == ["name", "calendar", "colour", "order"]
```

Append to `tests/integration/wagtail/test_wagtail.py` (add `from htmx_calendar.models import EventCategory` and `from htmx_calendar.wagtail_hooks import EventCategorySnippetViewSet` to its imports):

```python
@pytest.mark.django_db
def test_category_snippets_are_filtered_by_site(site, calendar, rf):
    other_site = Site.objects.create(domain="wagtail-other.com", name="WagtailOther")
    other = Calendar.objects.create(site=other_site, name="Other Cal", slug="other-cal")
    concert = EventCategory.objects.create(calendar=calendar, name="Concert")
    EventCategory.objects.create(calendar=other, name="Fair")
    request = rf.get("/")
    request.site = site

    queryset = EventCategorySnippetViewSet().get_queryset(request)

    assert list(queryset) == [concert]
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_checks.py tests/core/test_options.py tests/core/test_admin.py -q`
Expected: among the new tests, 4 fail — `test_label_provider_that_cannot_be_imported` and `test_label_provider_that_is_not_a_provider` (no E004 yet), `test_provider_menu_shows_verbose_names` (the menu shows names), `test_categories_are_in_the_admin` (`KeyError`) — and 2 pass already, guarding the change: `test_valid_label_provider`, `test_provider_menu_falls_back_to_the_name`.

Run: `make test-wagtail`
Expected: the new test fails with `ImportError: cannot import name 'EventCategorySnippetViewSet'` at collection.

- [ ] **Step 3: The provider check**

In `htmx_calendar/checks.py`, add the import `from .labels import LabelProvider` (sorted position), add:

```python
def _check_label_providers():
    errors = []
    for name, path in getattr(settings, "CALENDAR_LABEL_PROVIDERS", {}).items():
        try:
            provider = import_from_setting(path)
        except IMPORT_ERRORS as exc:
            errors.append(
                Error(
                    f"CALENDAR_LABEL_PROVIDERS[{name!r}] {path!r} cannot be "
                    f"imported: {exc}",
                    id="htmx_calendar.E004",
                ),
            )
            continue
        if not (isinstance(provider, type) and issubclass(provider, LabelProvider)):
            errors.append(
                Error(
                    f"CALENDAR_LABEL_PROVIDERS[{name!r}] {path!r} is not a "
                    "LabelProvider subclass.",
                    id="htmx_calendar.E004",
                ),
            )
    return errors
```

and make `check_calendar_settings` return `[*_check_policy(), *_check_rules(), *_check_defaults(), *_check_label_providers(), *_check_leftovers()]` (wrap the line to fit 88 columns).

- [ ] **Step 4: The provider menu**

In `htmx_calendar/options.py`, replace `label_provider_choices` with:

```python
def label_provider_choices():
    return [
        (name, _provider_verbose_name(name, path))
        for name, path in registered_label_providers().items()
    ]


def _provider_verbose_name(name, path):
    try:
        provider = import_from_setting(path)
    except (ImportError, AttributeError, ValueError):
        return name
    return getattr(provider, "verbose_name", "") or name
```

- [ ] **Step 5: Admin and Wagtail**

In `htmx_calendar/admin.py`, add `from .models import EventCategory` and:

```python
@admin.register(EventCategory)
class EventCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "calendar", "colour", "order")
    list_filter = ("calendar",)
    prepopulated_fields = {"slug": ("name",)}
```

(two blank lines between the module's top-level definitions, including the existing ones).

In `htmx_calendar/wagtail_hooks.py`, inside the `try:` block: add `from .models import EventCategory` beside the `Calendar` import, and after `register_snippet(CalendarSnippetViewSet)` add:

```python
    class EventCategorySnippetViewSet(SnippetViewSet):
        """Snippet viewset for EventCategory, filtered by request site."""

        model = EventCategory
        list_display = ["name", "calendar", "colour", "order"]
        panels = [
            FieldPanel("calendar"),
            FieldPanel("name"),
            FieldPanel("slug"),
            FieldPanel("colour"),
            FieldPanel("order"),
        ]

        def get_queryset(self, request):
            """Return only categories of calendars on the request site."""
            return EventCategory.objects.filter(calendar__site=request.site)

    register_snippet(EventCategorySnippetViewSet)
```

and update the module docstring's first paragraph to say it registers Calendar and EventCategory as snippets, filtered by the current request site.

- [ ] **Step 6: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_checks.py tests/core/test_options.py tests/core/test_admin.py -q`
Expected: all pass.

Run: `make test`
Expected: both suites pass (Wagtail: 5 passed).

- [ ] **Step 7: Commit**

```bash
git add htmx_calendar/admin.py htmx_calendar/wagtail_hooks.py htmx_calendar/checks.py htmx_calendar/options.py tests
git commit -m "feat: categories in the admin and Wagtail; label provider check and menu"
```

---

### Task 6: Docs and the final checks

**Files:**
- Modify: `README.md`, `CHANGELOG.md`

- [ ] **Step 1: README**

- Insert a new section `## 8. Labels` before `## 8. django CMS`, and renumber the following sections: `8. django CMS` → `9.`, `9. Wagtail integration` → `10.`, `10. Development` → `11.`, `11. Settings reference` → `12.`. Then run `grep -n -e "section [0-9]" -e "sections [0-9]" README.md` and update every reference to a renumbered section.
- The new section's text:

````markdown
## 8. Labels

Events can carry **labels** (categories, tags, …). The calendar colours an
event by its first coloured label, lists an event's labels in its summary,
and, above the grid, shows a legend whose checkboxes filter the grid. The
legend appears only when the calendar has labels.

Filtering happens on the server: choosing labels re-fetches the grid shown
with `label=<key>` repeated, and navigating keeps the selection. Labels of
one group (e.g. two categories) combine with OR; labels of different groups
(a category and a tag) with AND.

### Categories

The built-in `categories` provider is on by default. Categories belong to a
calendar: create them in the Django admin or the Wagtail "Event categories"
snippets, with an optional colour (`#rrggbb`) and an order. Editors choose
an event's categories in the event form.

### Your own labels

A label provider supplies a calendar's labels from anywhere, for example a
tag model in your own app:

```python
from htmx_calendar.labels import Label, LabelProvider

from myapp.models import EventTag


class TagProvider(LabelProvider):
    verbose_name = "Tags"

    def _label(self, tag):
        return Label(key=f"tag:{tag.slug}", name=tag.name, colour=tag.colour, group="Tag")

    def labels(self, calendar):
        return [self._label(t) for t in EventTag.objects.filter(site=calendar.site)]

    def labels_for_events(self, calendar, event_ids):
        found = {}
        links = EventTag.events.through.objects.filter(event_id__in=event_ids)
        for link in links.select_related("eventtag"):
            found.setdefault(link.event_id, []).append(self._label(link.eventtag))
        return found

    def filter_events(self, calendar, events, keys):
        slugs = [k.removeprefix("tag:") for k in keys if k.startswith("tag:")]
        return events.filter(eventtag__slug__in=slugs).distinct()
```

Register it, then list it in a calendar's label providers (section 7):

```python
CALENDAR_LABEL_PROVIDERS = {"tags": "myapp.labels.TagProvider"}
```

`labels_for_events` must use a fixed number of queries, whatever the number
of events. To let editors set the labels in the event form, also implement
`form_field(calendar)`, `initial(calendar, event)` and
`save(calendar, event, value)`; the field appears as `labels_<name>`.

### Styling

Event elements carry `data-cal-labels="<keys>"` and, when a label has a
colour, the CSS variable `--cal-event-colour`. The package stylesheet draws
a bar on the event's leading edge and a swatch in the legend; override
`[data-cal-labels]` and `[data-cal-label]` to change them.
````

- Section 7's options table: the `label_providers` row's meaning "Label sources (used from a later release)" becomes "Label providers, in order (section 8)".

- [ ] **Step 2: CHANGELOG**

In `[Unreleased]`:

- "### Added", the first bullet's "(`views`, `default_view`, `template_set`, and `label_providers` for a later release)" becomes "(`views`, `default_view`, `template_set` and `label_providers`)"; re-wrap the bullet to the file's width.
- Add to "### Added":

```markdown
- **Labels**: events are coloured by their first coloured label, the event
  summary lists its labels, and a legend above the grid filters it (OR
  within a group, AND across groups, on the server through HTMX). Labels
  come from providers registered in `CALENDAR_LABEL_PROVIDERS`; the
  built-in `categories` provider uses `EventCategory`, which gains `colour`
  and `order` and is editable in the Django admin, as a Wagtail snippet and
  in the event form.
- A system check (`htmx_calendar.E004`) for `CALENDAR_LABEL_PROVIDERS`.
```

- Add to "### Breaking":

```markdown
- `Occurrence.categories` is removed; `Occurrence.labels` (a tuple of
  `htmx_calendar.labels.Label`) replaces it. Template overrides that read
  `e.categories` should read `e.labels`.
- Categories sort by their new `order`, then name.
```

- [ ] **Step 3: Final checks**

Run: `make test`
Expected: both suites pass.

Run: `.venv/bin/python manage.py makemigrations --check --dry-run --settings=sandbox.plain.settings`
Expected: `No changes detected`.

Run: `make check-sandbox`
Expected: `Sandbox OK` twice.

- [ ] **Step 4: Commit**

```bash
git add README.md CHANGELOG.md
git commit -m "docs: labels, the categories provider and writing a provider"
```

---

## Noticed while planning, not in this plan

- A calendar cannot switch labels off: an empty `label_providers` is "not set" and falls back to the default `["categories"]`. Harmless (no categories, no legend); a host that wants none can set `CALENDAR_DEFAULTS = {"label_providers": [...]}` to another provider.
- The new strings ("Category", "Categories", "colour", "order", the colour help and error) and part 1's option strings have no French translations yet; on a French-only site such as Saint-Laurent the legend heading shows "Category". A small follow-up: `makemessages -l fr`, translate, `compilemessages`.
- The frozen django CMS plugin gets labels on its events (the services attach them) but no legend, since it renders without `cal_label_groups`.
- `AddEventForm` is built in every grid context (for its media), so a grid render now also asks each provider for its form field (one query for categories).
