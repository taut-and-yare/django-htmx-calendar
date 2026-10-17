# Event visibility — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let an event have an audience of its own (logged-in users, or chosen groups) that narrows its calendar's visibility, decided by the permission policy and enforced everywhere events are shown.

**Architecture:** `Event` gains `audience` and `audience_groups`. The policy gains `visible_memberships(user, calendar, memberships) -> QuerySet` (status rule plus audience rule, editors see all) and `audience_groups(calendar)`. The grid context passes the visible memberships to the services instead of statuses; the summary and edit views 404 outside them; the legend lists only labels carried by visible events. The event form edits the audience; editors see a marker.

**Tech Stack:** Django 5.2–6.1 (auth groups, `TextChoices`, ModelForm), htmx 2, vanilla JS (the event form script), pytest-django, tox.

**Spec:** `docs/superpowers/specs/2026-10-17-event-visibility-design.md`.

## Global Constraints

- `Event.audience`: char, blank, choices `""` ("Same as the calendar", default), `"authenticated"` ("Logged-in users"), `"groups"` ("Chosen groups"); `Event.audience_groups`: many-to-many to `auth.Group`, blank, read only when `audience == "groups"`. Existing events get `""`.
- Nobody sees an event without being allowed to view its calendar (`can(user, "view", calendar)`, already checked by the views and `{% render_calendar %}`). Within that, a visitor sees an event only if its status (`visible_statuses`) and its audience allow it. `""`: everyone who may view the calendar. `authenticated`: logged-in users. `groups`: logged-in users in at least one of `audience_groups`. Users who may edit (`can(user, "edit_event", calendar)`) see every event. A `groups` event with no group is visible only to editors.
- Outside its audience an event leaves no trace: not in the grids, the "+N more" counts, the week and day lanes, the label filter's results or the legend; its summary and edit URLs answer 404.
- The policy decides, on querysets, never by looping over events in Python. `CalendarPolicy.visible_memberships(user, calendar, memberships)` and `CalendarPolicy.audience_groups(calendar)` have defaults, so existing policies keep working. `htmx_calendar.permissions` exposes `visible_memberships(user, calendar, memberships)` and `audience_groups(calendar)`.
- The services and the four grid builders take `memberships` (a queryset of the calendar's `EventInCalendar`) instead of `statuses` / `include_statuses`; without it they show only published events without an audience of their own.
- The legend (`cal_label_groups`) lists only labels carried by at least one visible event of the calendar, in any period; `cal_selected_labels` keeps only keys the legend shows.
- The event form always has the audience field; "Chosen groups" and the group checkboxes appear only when `audience_groups(calendar)` is not empty; "Chosen groups" needs a group; groups the form does not offer are kept; a form template that leaves the field out keeps the audience.
- Editors see `data-cal-audience="authenticated|groups"` on restricted events and a "Visible to: …" line in the summary; nobody else does.
- django CMS files (`cms_plugins.py`, `cms_monthly_calendar.html`) are frozen. No Django signal receivers in new code (the owner dislikes them).
- Test conventions from `CLAUDE.md`: pytest-django fixtures (`rf`, `client`, `settings`, `django_assert_max_num_queries`), no `override_settings`, imports at module top level, two blank lines between top-level definitions.

## Review Focus

1. **A visitor who knows or guesses a restricted event's URL** (summary, edit form). It answers 404. Test: Task 2 `test_restricted_event_urls_answer_404`.
2. **A busy day with restricted events.** The month cell's first two events and its "+N more" count only consider visible events; the week and day lanes too. Tests: Task 2 `test_month_hides_restricted_events_and_their_count`, `test_week_and_day_hide_restricted_events`.
3. **A user in several of an event's groups.** The event appears once. Test: Task 1 `test_group_members_see_their_groups_events_once`.
4. **An editor edits an event whose groups were set elsewhere** (the admin, another calendar's offer). Those groups survive. Test: Task 3 `test_editing_keeps_groups_the_form_does_not_offer`.
5. **A category used only by restricted events, or by none.** It is not in the public legend, in any month, and selecting it is ignored. Tests: Task 2 `test_legend_lists_only_labels_of_visible_events`, `test_legend_is_the_same_in_every_period`, `test_a_selected_hidden_label_is_dropped`.

## Execution notes for this machine

- Run shell commands one at a time; stop at the first failure and report it.
- A shell hook rewrites commands through `rtk`; if pytest output looks wrong, rerun as `rtk proxy .venv/bin/python -m pytest <args>`. `cat` through the hook can fail; read files with the editor's read tool.
- `grep` checks whose expected result is "no output" exit with status 1; that is the passing result.
- `.venv` is Python 3.11 until the owner recreates it: `make test` (core and Wagtail suites) works on it; the six tox environments cover the declared range (`make test-matrix`, about two and a half minutes, output redirected to a file).
- `manage.py` (repo root) commands use `--settings=sandbox.plain.settings`. If `make check-sandbox` fails on a missing column, run `make migrate` first.

## File structure

| Path | Responsibility |
|---|---|
| `htmx_calendar/models.py` | `Event.Audience`, `Event.audience`, `Event.audience_groups` |
| `htmx_calendar/migrations/0016_event_audience.py` (new, generated) | Those fields |
| `htmx_calendar/policy.py` | `visible_memberships`, `audience_groups`, `audience_events(user)` |
| `htmx_calendar/permissions.py` | Entry points `visible_memberships`, `audience_groups` |
| `htmx_calendar/services.py` | `public_memberships`; services and builders take `memberships` |
| `htmx_calendar/labels.py` | `used_labels` |
| `htmx_calendar/rendering.py` | Visible memberships, legend from them, `cal_can_edit` |
| `htmx_calendar/views.py` | Summary and edit 404 outside the visible memberships |
| `htmx_calendar/forms.py`, templates, JS, CSS, `admin.py`, `locale/fr` | Editing, markers, translations |
| `tests/core/policies.py` | `HideAllPolicy`, `CalendarGroupsPolicy` |
| `tests/core/test_visibility.py`, `test_visibility_views.py`, `test_audience_form.py` (new) | Tests |

---

### Task 1: The audience and the policy

**Files:**
- Modify: `htmx_calendar/models.py` (`Event`), `htmx_calendar/policy.py`, `htmx_calendar/permissions.py`, `tests/core/policies.py`
- Create: `tests/core/test_visibility.py`
- Create (generated): `htmx_calendar/migrations/0016_event_audience.py`

**Interfaces:**
- Produces: `Event.Audience` (`CALENDAR = ""`, `AUTHENTICATED = "authenticated"`, `GROUPS = "groups"`); `Event.audience`; `Event.audience_groups`; `CalendarPolicy.visible_memberships(user, calendar, memberships) -> QuerySet`; `CalendarPolicy.audience_groups(calendar) -> QuerySet[Group]`; `policy.audience_events(user) -> QuerySet` (a `values("pk")` subquery of the events whose own audience admits `user`); `permissions.visible_memberships(user, calendar, memberships)`; `permissions.audience_groups(calendar)`; test policies `tests.core.policies.HideAllPolicy` (shows no event), `tests.core.policies.CalendarGroupsPolicy` (offers only groups named `"<calendar slug>-…"`) and `tests.core.policies.PrivateSlugPolicy` (calendars whose slug starts with "private" are for logged-in users).

- [ ] **Step 1: Write the test policies and tests**

In `tests/core/policies.py`, add to the imports `from django.contrib.auth.models import Group` and `from htmx_calendar.policy import DefaultPolicy` (sorted position, one per line, beside the existing `CalendarPolicy` import), and append:

```python
class HideAllPolicy(DefaultPolicy):
    """Shows no event to anyone."""

    def visible_memberships(self, user, calendar, memberships):
        return memberships.none()


class CalendarGroupsPolicy(DefaultPolicy):
    """Offers only the groups named after the calendar: "<slug>-…"."""

    def audience_groups(self, calendar):
        return Group.objects.filter(name__startswith=f"{calendar.slug}-")


class PrivateSlugPolicy(DefaultPolicy):
    """Calendars whose slug starts with "private" are for logged-in users."""

    def can(self, user, action, calendar, event=None):
        if action == ACTION_VIEW and calendar.slug.startswith("private"):
            return user.is_authenticated
        return super().can(user, action, calendar, event)
```

(`ACTION_VIEW` is already imported in that file, for `PrivatePolicy`.) The Wagtail tox environments run `tests/core` under Wagtail's settings, whose migrations create default groups ("Moderators", "Editors"): tests must not assume the group table starts empty.

Create `tests/core/test_visibility.py`:

```python
import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.models import Group

from htmx_calendar.models import Event
from htmx_calendar.models import EventInCalendar
from htmx_calendar.permissions import audience_groups
from htmx_calendar.permissions import visible_memberships
from tests.core.helpers import linked_event

ANONYMOUS = AnonymousUser()


def _titles(user, calendar):
    memberships = visible_memberships(user, calendar, calendar.event_memberships.all())
    return sorted(membership.event.title for membership in memberships)


@pytest.fixture
def members():
    return Group.objects.create(name="Members")


@pytest.fixture
def board():
    return Group.objects.create(name="Board")


@pytest.fixture
def events(calendar, event_factory, members, board):
    """Outing (as the calendar), Talk (logged-in users), Meeting (members, board)."""
    linked_event(event_factory, calendar, title="Outing")
    linked_event(
        event_factory,
        calendar,
        title="Talk",
        audience=Event.Audience.AUTHENTICATED,
    )
    meeting = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    meeting.audience_groups.add(members, board)
    return calendar


@pytest.mark.django_db
def test_events_default_to_the_calendars_visibility(calendar, event_factory):
    event = linked_event(event_factory, calendar, title="Outing")

    assert event.audience == Event.Audience.CALENDAR == ""


@pytest.mark.django_db
def test_anonymous_sees_only_events_without_an_audience(events):
    assert _titles(ANONYMOUS, events) == ["Outing"]


@pytest.mark.django_db
def test_logged_in_users_see_authenticated_events(events, regular_user):
    assert _titles(regular_user, events) == ["Outing", "Talk"]


@pytest.mark.django_db
def test_group_members_see_their_groups_events_once(events, regular_user, members, board):
    regular_user.groups.add(members, board)

    assert _titles(regular_user, events) == ["Meeting", "Outing", "Talk"]


@pytest.mark.django_db
def test_editors_see_every_event(events, staff_user):
    assert _titles(staff_user, events) == ["Meeting", "Outing", "Talk"]


@pytest.mark.django_db
def test_a_groups_event_without_groups_is_for_editors_only(
    calendar,
    event_factory,
    regular_user,
    staff_user,
    members,
):
    regular_user.groups.add(members)
    linked_event(event_factory, calendar, title="Secret", audience=Event.Audience.GROUPS)

    assert _titles(regular_user, calendar) == []
    assert _titles(staff_user, calendar) == ["Secret"]


@pytest.mark.django_db
def test_audience_and_status_both_apply(calendar, event_factory, regular_user):
    linked_event(
        event_factory,
        calendar,
        status=EventInCalendar.Status.PENDING,
        title="Draft talk",
        audience=Event.Audience.AUTHENTICATED,
    )

    assert _titles(regular_user, calendar) == []


@pytest.mark.django_db
def test_the_policy_decides(events, settings):
    settings.CALENDAR_POLICY = "tests.core.policies.HideAllPolicy"

    assert _titles(ANONYMOUS, events) == []


@pytest.mark.django_db
def test_every_group_is_offered_by_default(calendar, members, board):
    offered = set(audience_groups(calendar))

    assert {members, board} <= offered
    assert offered == set(Group.objects.all())


@pytest.mark.django_db
def test_a_policy_limits_the_groups_offered(calendar, members, settings):
    settings.CALENDAR_POLICY = "tests.core.policies.CalendarGroupsPolicy"
    own = Group.objects.create(name=f"{calendar.slug}-members")

    assert list(audience_groups(calendar)) == [own]
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_visibility.py -q`
Expected: collection error, `ImportError: cannot import name 'audience_groups' from 'htmx_calendar.permissions'`.

- [ ] **Step 3: The model fields**

In `htmx_calendar/models.py`, inside `class Event`, before its first field, add:

```python
    class Audience(models.TextChoices):
        CALENDAR = "", _("Same as the calendar")
        AUTHENTICATED = "authenticated", _("Logged-in users")
        GROUPS = "groups", _("Chosen groups")
```

and after the `photo` field, add:

```python
    audience = models.CharField(
        _("who can see this event"),
        max_length=16,
        blank=True,
        default=Audience.CALENDAR,
        choices=Audience.choices,
    )
    audience_groups = models.ManyToManyField(
        "auth.Group",
        blank=True,
        related_name="+",
        verbose_name=_("groups"),
        help_text=_("Used when only chosen groups may see the event."),
    )
```

Run: `.venv/bin/python manage.py makemigrations htmx_calendar --name event_audience --settings=sandbox.plain.settings`
Expected: it writes `htmx_calendar/migrations/0016_event_audience.py`, adding `audience` and `audience_groups` to event.

Run: `.venv/bin/python manage.py makemigrations --check --dry-run --settings=sandbox.plain.settings`
Expected: `No changes detected`.

- [ ] **Step 4: The policy**

In `htmx_calendar/policy.py`, add the imports (sorted position, one per line): `from django.contrib.auth.models import Group`, `from django.db.models import Q`, `from .models import Event`. Add these methods to `CalendarPolicy`, after `visible_statuses`:

```python
    def visible_memberships(self, user, calendar, memberships):
        """Narrow ``memberships`` (``EventInCalendar`` rows of ``calendar``) to
        those ``user`` may see.

        Keeps the statuses of ``visible_statuses``; unless ``user`` may edit
        the calendar's events, keeps only events whose own audience admits
        ``user``. Viewing the calendar itself (``can(user, "view", calendar)``)
        is checked by the views and tags. Override it for any other rule; it
        must return a queryset of ``memberships``.
        """
        memberships = memberships.filter(
            status__in=self.visible_statuses(user, calendar),
        )
        if self.can(user, ACTION_EDIT_EVENT, calendar):
            return memberships
        return memberships.filter(event__in=audience_events(user))

    def audience_groups(self, calendar):  # noqa: ARG002
        """Return the groups the event form may offer for ``calendar``."""
        return Group.objects.all()
```

and add this function after the policy classes (before `get_policy`):

```python
def audience_events(user):
    """Return the events whose own audience admits ``user``, as a subquery."""
    admitted = Q(audience=Event.Audience.CALENDAR)
    if getattr(user, "is_authenticated", False):
        admitted |= Q(audience=Event.Audience.AUTHENTICATED)
        admitted |= Q(
            audience=Event.Audience.GROUPS,
            audience_groups__in=user.groups.all(),
        )
    return Event.objects.filter(admitted).values("pk")
```

In `htmx_calendar/permissions.py`, add after `visible_statuses`:

```python
def visible_memberships(user, calendar, memberships):
    """Return the memberships of ``calendar`` that ``user`` may see."""
    return get_policy().visible_memberships(user, calendar, memberships)


def audience_groups(calendar):
    """Return the groups the event form may offer for ``calendar``."""
    return get_policy().audience_groups(calendar)
```

and add `"audience_groups"` and `"visible_memberships"` to `__all__` (sorted).

- [ ] **Step 5: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_visibility.py -q`
Expected: 10 passed.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 6: Commit**

```bash
git add htmx_calendar/models.py htmx_calendar/migrations/0016_event_audience.py htmx_calendar/policy.py htmx_calendar/permissions.py tests/core/policies.py tests/core/test_visibility.py
git commit -m "feat: event audiences and the policy's visible_memberships"
```

---

### Task 2: Enforce visibility in grids, the legend, the summary and the edit form

**Files:**
- Create: `tests/core/test_visibility_views.py`
- Modify: `htmx_calendar/services.py`, `htmx_calendar/labels.py`, `htmx_calendar/rendering.py`, `htmx_calendar/views.py`, `tests/core/test_services.py`, `tests/core/test_label_filtering.py`

**Interfaces:**
- Consumes: `permissions.visible_memberships`, `Event.Audience`, `tests.core.policies.HideAllPolicy` (Task 1); `labels.calendar_labels`, `labels.labels_by_event` (existing).
- Produces: `services.public_memberships(calendar) -> QuerySet` (published memberships whose event has no audience of its own); `occurrences_for_calendar_between(calendar, start, end, *, memberships=None, label_keys=None, providers=None)` (no `include_statuses`); the four `get_*_context(calendar, <date args>, memberships=None, label_keys=None, providers=None)` (no `statuses`); `labels.used_labels(calendar, providers, event_ids) -> list[Label]`; `grid_context` computes the visible memberships and builds the legend from them.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_visibility_views.py`:

```python
from datetime import datetime
from http import HTTPStatus

import pytest
from django.contrib.auth.models import AnonymousUser
from django.template import Context
from django.template import Template
from django.urls import reverse
from django.utils import timezone

from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from htmx_calendar.services import get_monthly_context
from tests.core.helpers import event_url
from tests.core.helpers import linked_event

FRAGMENT = {"HTTP_HX_REQUEST": "true"}
GRID_KWARGS = {
    "monthly": {"year": 2026, "month": 3},
    "weekly": {"year": 2026, "week": 11},
    "daily": {"year": 2026, "month": 3, "day": 10},
}


def _march_10(event_factory, calendar, title, hour, **kwargs):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(2026, 3, 10, hour, 0), tz)  # noqa: DTZ001
    return linked_event(event_factory, calendar, title=title, dtstart=start, **kwargs)


def _grid(client, calendar, mode="monthly", query=""):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **GRID_KWARGS[mode]},
    )
    return client.get(url + query, **FRAGMENT)


def _legend_keys(response):
    return [
        label.key
        for _group, labels in response.context["cal_label_groups"]
        for label in labels
    ]


@pytest.fixture
def day(calendar, event_factory):
    """10 March 2026: Outing 9:00, Board meeting 10:00 (logged-in users), Walk 11:00."""
    _march_10(event_factory, calendar, "Outing", 9)
    _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )
    _march_10(event_factory, calendar, "Walk", 11)
    return calendar


@pytest.fixture
def categorised(calendar, event_factory):
    """Outing (Nature) for everyone, Board meeting (Board) for logged-in users;
    the category Unused is on no event."""
    nature = EventCategory.objects.create(calendar=calendar, name="Nature")
    board = EventCategory.objects.create(calendar=calendar, name="Board")
    EventCategory.objects.create(calendar=calendar, name="Unused")
    outing = _march_10(event_factory, calendar, "Outing", 9)
    meeting = _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )
    EventInCalendar.objects.get(calendar=calendar, event=outing).categories.add(nature)
    EventInCalendar.objects.get(calendar=calendar, event=meeting).categories.add(board)
    return calendar


@pytest.mark.django_db
def test_month_hides_restricted_events_and_their_count(client, day):
    body = _grid(client, day).content.decode()

    assert "Board meeting" not in body
    assert "Walk" in body
    assert "+1 more" not in body


@pytest.mark.django_db
def test_logged_in_users_see_it_and_the_count_includes_it(client, day, regular_user):
    client.force_login(regular_user)

    body = _grid(client, day).content.decode()

    assert "Board meeting" in body
    assert "+1 more" in body


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["weekly", "daily"])
def test_week_and_day_hide_restricted_events(client, day, mode):
    body = _grid(client, day, mode).content.decode()

    assert "Board meeting" not in body
    assert "Outing" in body


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["event_detail", "edit_event"])
def test_restricted_event_urls_answer_404(client, calendar, event_factory, name):
    event = _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )

    response = client.get(event_url(name, calendar, event))

    assert response.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_the_audience_may_open_the_summary(client, calendar, event_factory, regular_user):
    event = _march_10(
        event_factory,
        calendar,
        "Board meeting",
        10,
        audience=Event.Audience.AUTHENTICATED,
    )
    client.force_login(regular_user)

    response = client.get(event_url("event_detail", calendar, event))

    assert response.status_code == HTTPStatus.OK


@pytest.mark.django_db
def test_embedded_calendar_hides_restricted_events(rf, calendar, event_factory):
    linked_event(event_factory, calendar, title="Outing")
    linked_event(
        event_factory,
        calendar,
        title="Board meeting",
        audience=Event.Audience.AUTHENTICATED,
    )
    request = rf.get("/")
    request.user = AnonymousUser()
    request.site = calendar.site

    html = Template("{% load cal_tags %}{% render_calendar calendar %}").render(
        Context({"request": request, "calendar": calendar}),
    )

    assert "Outing" in html
    assert "Board meeting" not in html


@pytest.mark.django_db
def test_an_event_follows_each_of_its_calendars(
    client,
    calendar,
    site,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = "tests.core.policies.PrivateSlugPolicy"
    private = Calendar.objects.create(site=site, name="Members", slug="private-members")
    outing = _march_10(event_factory, calendar, "Outing", 9)
    EventInCalendar.objects.create(
        event=outing,
        calendar=private,
        status=EventInCalendar.Status.PUBLISHED,
    )

    public_body = _grid(client, calendar).content.decode()
    private_response = _grid(client, private)

    assert "Outing" in public_body
    assert private_response.status_code == HTTPStatus.NO_CONTENT
    assert "Outing" not in private_response.content.decode()


@pytest.mark.django_db
def test_legend_lists_only_labels_of_visible_events(client, categorised):
    assert _legend_keys(_grid(client, categorised)) == ["category:nature"]


@pytest.mark.django_db
def test_legend_for_the_audience(client, categorised, regular_user):
    client.force_login(regular_user)

    keys = _legend_keys(_grid(client, categorised))

    assert keys == ["category:board", "category:nature"]


@pytest.mark.django_db
def test_legend_is_the_same_in_every_period(client, categorised):
    url = reverse(
        "htmx_calendar:monthly",
        kwargs={"calendar_slug": categorised.slug, "year": 2026, "month": 4},
    )

    assert _legend_keys(client.get(url, **FRAGMENT)) == ["category:nature"]


@pytest.mark.django_db
def test_a_selected_hidden_label_is_dropped(client, categorised):
    response = _grid(client, categorised, query="?label=category:board")

    assert response.context["cal_selected_labels"] == set()


@pytest.mark.django_db
def test_builders_without_memberships_show_published_events_without_an_audience(
    day,
    event_factory,
):
    _march_10(event_factory, day, "Draft", 12, status=EventInCalendar.Status.PENDING)

    ctx = get_monthly_context(day, year=2026, month=3)

    titles = sorted(e.title for d in ctx["days"] for e in d.get("events", []))
    assert titles == ["Outing", "Walk"]


@pytest.mark.django_db
def test_a_host_policy_decides_what_grids_and_summaries_show(client, day, settings):
    settings.CALENDAR_POLICY = "tests.core.policies.HideAllPolicy"
    outing = Event.objects.get(title="Outing")

    body = _grid(client, day).content.decode()
    summary = client.get(event_url("event_detail", day, outing))

    assert "Outing" not in body
    assert summary.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_grid_queries_do_not_grow_with_events(
    client,
    calendar,
    event_factory,
    django_assert_max_num_queries,
):
    for hour in (9, 10):
        _march_10(event_factory, calendar, f"E{hour}", hour)
    with django_assert_max_num_queries(100) as few:
        _grid(client, calendar)
    for hour in (11, 12, 13, 14):
        _march_10(event_factory, calendar, f"E{hour}", hour)

    with django_assert_max_num_queries(100) as many:
        _grid(client, calendar)

    assert len(many.captured_queries) == len(few.captured_queries)
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_visibility_views.py -q`
Expected: 12 failed, 4 passed. The four that pass already guard the change: `test_logged_in_users_see_it_and_the_count_includes_it`, `test_the_audience_may_open_the_summary`, `test_an_event_follows_each_of_its_calendars` (the calendar's `view` check exists already; an HTMX request refused to an anonymous visitor answers 204 with `HX-Redirect`), `test_grid_queries_do_not_grow_with_events`.

- [ ] **Step 3: The services take memberships**

In `htmx_calendar/services.py`:

Add, before `occurrences_for_calendar_between`:

```python
def public_memberships(calendar):
    """Return the memberships anyone may see: published events without an
    audience of their own."""
    return calendar.event_memberships.filter(
        status=EventInCalendar.Status.PUBLISHED,
        event__audience=Event.Audience.CALENDAR,
    )
```

In `occurrences_for_calendar_between`: replace the keyword parameter `include_statuses: set[str] | None = None,` by `memberships=None,`; in its docstring replace the `include_statuses:` entry by

```
        memberships: The calendar's memberships to expand, already narrowed to
            what the viewer may see (see
            ``htmx_calendar.permissions.visible_memberships``). Defaults to
            published events without an audience of their own.
```

and replace the lines

```python
    memberships = calendar.event_memberships.select_related("event").all()

    if include_statuses is not None:
        memberships = memberships.filter(status__in=include_statuses)
```

by

```python
    if memberships is None:
        memberships = public_memberships(calendar)
    memberships = memberships.select_related("event")
```

In each of `get_monthly_context`, `get_yearly_context`, `get_daily_context` and `get_weekly_context`: replace the parameter `statuses: set[str] | None = None,` by `memberships=None,`, and in its `occurrences_for_calendar_between(...)` call replace the whole `include_statuses=(…),` argument by `memberships=memberships,`.

In the module docstring: the line `- occurrences_for_calendar_between(calendar, start, end, include_statuses)` becomes `- occurrences_for_calendar_between(calendar, start, end, memberships=…)`, and in the usage example the line `include_statuses={EventInCalendar.Status.PUBLISHED},` becomes `memberships=visible_memberships(user, calendar, calendar.event_memberships.all()),`.

Run: `grep -n "statuses" htmx_calendar/services.py`
Expected: no output.

- [ ] **Step 4: Update the tests that passed statuses**

In `tests/core/test_services.py`, every `occurrences_for_calendar_between(...)` call: delete its `include_statuses={EventInCalendar.Status.PUBLISHED},` argument (the default is published events without an audience, which those tests' events are); the one call passing `include_statuses={EventInCalendar.Status.PENDING, EventInCalendar.Status.PUBLISHED}` passes instead

```python
        memberships=cal.event_memberships.filter(
            status__in=[EventInCalendar.Status.PENDING, EventInCalendar.Status.PUBLISHED],
        ),
```

In `tests/core/test_label_filtering.py`, `_occurrences`: delete the `include_statuses={EventInCalendar.Status.PUBLISHED},` argument.

Run: `grep -rn "include_statuses\|statuses=" tests htmx_calendar --include="*.py"`
Expected: no output.

- [ ] **Step 5: The legend from visible events; the grid context**

In `htmx_calendar/labels.py`, add after `calendar_labels`:

```python
def used_labels(calendar, providers, event_ids):
    """Return the labels at least one of ``event_ids`` carries, in provider order."""
    used = {
        label.key
        for labels in labels_by_event(calendar, providers, event_ids).values()
        for label in labels
    }
    return [label for label in calendar_labels(calendar, providers) if label.key in used]
```

In `htmx_calendar/rendering.py`: replace the imports `from .labels import calendar_labels` by `from .labels import used_labels` (keep `calendar_providers` and `group_labels`) and `from .permissions import visible_statuses` by `from .permissions import visible_memberships`; in `grid_context`, replace the body from `providers = …` to `ctx["cal_selected_labels"] = …` with:

```python
    providers = calendar_providers(calendar, cal_context["cal_options"])
    visible = visible_memberships(
        request.user,
        calendar,
        calendar.event_memberships.all(),
    )
    ctx = CONTEXT_BUILDERS[mode](
        calendar,
        memberships=visible,
        label_keys=list(label_keys),
        providers=providers,
        **date_kwargs,
    )
    ctx.update(cal_context)
    labels = used_labels(calendar, providers, visible.values("event_id"))
    offered = {label.key for label in labels}
    ctx["cal_label_groups"] = group_labels(labels)
    ctx["cal_selected_labels"] = {key for key in label_keys if key in offered}
```

(keep the following `ctx["cal_grid_url"] = …` and `return ctx` lines) and add to the docstring: "Only events ``request.user`` may see are shown, and the legend lists only labels those events carry."

- [ ] **Step 6: The summary and the edit form**

In `htmx_calendar/views.py`: replace the import `from .permissions import visible_statuses` by `from .permissions import visible_memberships`; add, before `edit_event_view`:

```python
def _ensure_visible(request, calendar, membership):
    """Answer 404 unless ``request.user`` may see ``membership``'s event."""
    shown = visible_memberships(
        request.user,
        calendar,
        EventInCalendar.objects.filter(pk=membership.pk),
    )
    if not shown.exists():
        raise Http404
```

In `edit_event_view` and `event_detail_view`, replace the two lines

```python
    if membership.status not in visible_statuses(request.user, calendar):
        raise Http404
```

by `_ensure_visible(request, calendar, membership)`; in `event_detail_view`'s docstring, "Events whose status the user may not see answer 404." becomes "Events the user may not see (status or audience) answer 404."

Run: `grep -n "visible_statuses" htmx_calendar/views.py htmx_calendar/rendering.py`
Expected: no output.

- [ ] **Step 7: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_visibility_views.py tests/core/test_services.py tests/core/test_label_filtering.py -q`
Expected: all pass.

Run: `make test`
Expected: both suites pass.

Run: `make test-cms`
Expected: `2 passed` (the frozen plugin calls `get_monthly_context` without memberships).

- [ ] **Step 8: Commit**

```bash
git add htmx_calendar/services.py htmx_calendar/labels.py htmx_calendar/rendering.py htmx_calendar/views.py tests/core/test_visibility_views.py tests/core/test_services.py tests/core/test_label_filtering.py
git commit -m "feat: grids, legend, summary and edit form show only visible events"
```

---

### Task 3: Edit the audience; markers for editors; translations

**Files:**
- Create: `tests/core/test_audience_form.py`
- Modify: `htmx_calendar/forms.py`, `htmx_calendar/templates/htmx_calendar/components/event_form_fields.html`, `htmx_calendar/static/htmx_calendar/htmx_calendar.js`, `htmx_calendar/static/htmx_calendar/htmx_calendar.css`, `htmx_calendar/rendering.py` (`grid_context`), `components/monthly_day_events.html`, `components/weekly_grid.html`, `components/daily_grid.html`, `htmx_calendar/templates/htmx_calendar/event_detail.html`, `htmx_calendar/admin.py`, `htmx_calendar/locale/fr/LC_MESSAGES/django.po` and `.mo`

**Interfaces:**
- Consumes: `Event.Audience`, `permissions.audience_groups`, `tests.core.policies.CalendarGroupsPolicy` (Task 1); the grid context (Task 2).
- Produces: `AddEventForm` fields `audience` (radio) and, when groups are offered, `audience_groups` (checkboxes); `AddEventForm.audience_groups_field` (bound field or None); grid context `cal_can_edit`; `data-cal-audience` on restricted events for editors; `[data-cal-show-if-groups]` hook in the form script.

- [ ] **Step 1: Write the tests**

Create `tests/core/test_audience_form.py`:

```python
from http import HTTPStatus

import pytest
from django.contrib import admin
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import translation

from htmx_calendar.admin import EventAdmin
from htmx_calendar.forms import AddEventForm
from htmx_calendar.models import Event
from tests.core.helpers import event_url
from tests.core.helpers import linked_event
from tests.core.helpers import one_off_data
from tests.core.helpers import post_add_event

CALENDAR_GROUPS = "tests.core.policies.CalendarGroupsPolicy"
FRAGMENT = {"HTTP_HX_REQUEST": "true"}


def _choices(form):
    return [value for value, _label in form.fields["audience"].choices]


def _month(client, calendar):
    url = reverse("htmx_calendar:monthly", kwargs={"calendar_slug": calendar.slug})
    return client.get(url, **FRAGMENT).content.decode()


@pytest.fixture
def members():
    return Group.objects.create(name="Members")


@pytest.fixture
def no_groups(db):
    """Remove any group (Wagtail's migrations create some), for this test only."""
    Group.objects.all().delete()


@pytest.mark.django_db
def test_without_groups_the_form_offers_two_audiences(calendar, no_groups):
    form = AddEventForm(calendar=calendar)

    assert _choices(form) == ["", "authenticated"]
    assert "audience_groups" not in form.fields


@pytest.mark.django_db
def test_with_groups_the_form_offers_chosen_groups(calendar, members):
    form = AddEventForm(calendar=calendar)

    assert _choices(form) == ["", "authenticated", "groups"]
    assert members in form.fields["audience_groups"].queryset


@pytest.mark.django_db
def test_audience_choices_are_translated(calendar, no_groups):
    with translation.override("fr"):
        form = AddEventForm(calendar=calendar)
        labels = [str(label) for _value, label in form.fields["audience"].choices]

    assert labels == ["Comme le calendrier", "Utilisateurs connectés"]


@pytest.mark.django_db
def test_adding_an_event_for_logged_in_users(client, staff_user, calendar):
    client.force_login(staff_user)

    post_add_event(client, calendar, {**one_off_data("Talk"), "audience": "authenticated"})

    assert Event.objects.get(title="Talk").audience == Event.Audience.AUTHENTICATED


@pytest.mark.django_db
def test_adding_an_event_for_chosen_groups(client, staff_user, calendar, members):
    client.force_login(staff_user)
    data = {
        **one_off_data("Meeting"),
        "audience": "groups",
        "audience_groups": [members.pk],
    }

    post_add_event(client, calendar, data)

    event = Event.objects.get(title="Meeting")
    assert event.audience == Event.Audience.GROUPS
    assert list(event.audience_groups.all()) == [members]


@pytest.mark.django_db
def test_chosen_groups_need_a_group(client, staff_user, calendar, members):
    client.force_login(staff_user)

    response = post_add_event(
        client,
        calendar,
        {**one_off_data("Meeting"), "audience": "groups"},
    )

    assert response.status_code == HTTPStatus.OK
    assert not Event.objects.filter(title="Meeting").exists()


@pytest.mark.django_db
def test_a_group_the_policy_does_not_offer_is_refused(
    client,
    staff_user,
    calendar,
    members,
    settings,
):
    settings.CALENDAR_POLICY = CALENDAR_GROUPS
    Group.objects.create(name=f"{calendar.slug}-members")
    client.force_login(staff_user)
    data = {
        **one_off_data("Meeting"),
        "audience": "groups",
        "audience_groups": [members.pk],
    }

    response = post_add_event(client, calendar, data)

    assert response.status_code == HTTPStatus.OK
    assert not Event.objects.filter(title="Meeting").exists()


@pytest.mark.django_db
def test_editing_keeps_groups_the_form_does_not_offer(
    client,
    staff_user,
    calendar,
    members,
    event_factory,
    settings,
):
    settings.CALENDAR_POLICY = CALENDAR_GROUPS
    own = Group.objects.create(name=f"{calendar.slug}-members")
    event = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    event.audience_groups.add(members)
    client.force_login(staff_user)
    data = {**one_off_data("Meeting"), "audience": "groups", "audience_groups": [own.pk]}

    client.post(event_url("edit_event", calendar, event), data=data)

    assert set(event.audience_groups.all()) == {members, own}


@pytest.mark.django_db
def test_a_form_without_the_audience_field_keeps_the_audience(
    client,
    staff_user,
    calendar,
    event_factory,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Talk",
        audience=Event.Audience.AUTHENTICATED,
    )
    client.force_login(staff_user)

    client.post(event_url("edit_event", calendar, event), data=one_off_data("Talk"))

    event.refresh_from_db()
    assert event.audience == Event.Audience.AUTHENTICATED


@pytest.mark.django_db
def test_the_form_shows_the_audience_and_the_groups(client, staff_user, calendar, members):
    client.force_login(staff_user)
    url = reverse("htmx_calendar:add_event", kwargs={"calendar_slug": calendar.slug})

    body = client.get(url).content.decode()

    assert 'name="audience"' in body
    assert "data-cal-show-if-groups" in body
    assert 'name="audience_groups"' in body


@pytest.mark.django_db
def test_editors_see_the_audience_marker(client, staff_user, calendar, event_factory):
    linked_event(event_factory, calendar, title="Talk", audience=Event.Audience.AUTHENTICATED)
    client.force_login(staff_user)

    assert 'data-cal-audience="authenticated"' in _month(client, calendar)


@pytest.mark.django_db
def test_the_audience_does_not_see_the_marker(client, regular_user, calendar, event_factory):
    linked_event(event_factory, calendar, title="Talk", audience=Event.Audience.AUTHENTICATED)
    client.force_login(regular_user)

    body = _month(client, calendar)

    assert "Talk" in body
    assert "data-cal-audience" not in body


@pytest.mark.django_db
def test_editors_see_who_can_see_the_event(
    client,
    staff_user,
    calendar,
    members,
    event_factory,
):
    event = linked_event(
        event_factory,
        calendar,
        title="Meeting",
        audience=Event.Audience.GROUPS,
    )
    event.audience_groups.add(members)
    client.force_login(staff_user)

    body = client.get(event_url("event_detail", calendar, event)).content.decode()

    assert "Visible to:" in body
    assert "Members" in body


def test_the_admin_edits_the_audience(rf):
    request = rf.get("/")
    request.user = AnonymousUser()

    form_class = EventAdmin(Event, admin.site).get_form(request)

    assert {"audience", "audience_groups"} <= set(form_class.base_fields)
    assert EventAdmin.filter_horizontal == ("audience_groups",)
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_audience_form.py -q`
Expected: 12 failed, 2 passed (`test_a_form_without_the_audience_field_keeps_the_audience` and `test_the_audience_does_not_see_the_marker` already hold and guard the change).

- [ ] **Step 3: The form**

In `htmx_calendar/forms.py`, add the import `from .permissions import audience_groups` (sorted position). In `AddEventForm.Meta`: add `"audience"` to `fields` (after `"photo"`) and add `widgets = {"audience": forms.RadioSelect}`. At the end of `__init__`, add:

```python
        offered_groups = audience_groups(calendar)
        groups_offered = offered_groups.exists()
        self.fields["audience"].required = False
        self.fields["audience"].choices = [
            (value, label)
            for value, label in Event.Audience.choices
            if value != Event.Audience.GROUPS or groups_offered
        ]
        if groups_offered:
            self.fields["audience_groups"] = forms.ModelMultipleChoiceField(
                queryset=offered_groups,
                required=False,
                widget=forms.CheckboxSelectMultiple,
                label=_("Groups"),
            )
            if self.instance.pk is not None:
                self.initial["audience_groups"] = list(
                    self.instance.audience_groups.values_list("pk", flat=True),
                )
```

Add after `label_fields`:

```python
    @property
    def audience_groups_field(self):
        """The bound group checkboxes, or None when no group is offered."""
        if "audience_groups" in self.fields:
            return self["audience_groups"]
        return None

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("audience") == Event.Audience.GROUPS:
            if not cleaned_data.get("audience_groups") and not self._kept_groups():
                self.add_error("audience_groups", _("Choose at least one group."))
        return cleaned_data

    def _kept_groups(self):
        """The event's groups the form does not offer; saving keeps them."""
        if self.instance.pk is None or "audience_groups" not in self.fields:
            return []
        offered = self.fields["audience_groups"].queryset
        return list(self.instance.audience_groups.exclude(pk__in=offered))
```

In `save`, inside the `with transaction.atomic():` block, after the `EventInCalendar.objects.get_or_create(...)` call, add:

```python
                if self.cleaned_data.get("audience") == Event.Audience.GROUPS:
                    instance.audience_groups.set(
                        [*self._kept_groups(), *self.cleaned_data["audience_groups"]],
                    )
```

and add to the class docstring's list: ``- The audience: "Chosen groups" and its group checkboxes appear only when the policy's ``audience_groups`` offers a group; groups the form does not offer are kept, and a form posted without the field keeps the event's audience``.

- [ ] **Step 4: Lay out the field; the form script**

In `components/event_form_fields.html`, append at the end of the file:

```django
{% cal_include "form_field" field=form.audience %}
{% if form.audience_groups_field %}
  <div data-cal-show-if-groups style="display:none">
    {% cal_include "form_field" field=form.audience_groups_field %}
  </div>
{% endif %}
```

In `htmx_calendar/static/htmx_calendar/htmx_calendar.js`, `initEventForm`:
- after `var recurrentEl = …;` add `var groupsEl = form.querySelector('[data-cal-show-if-groups]');`
- in `update()`, after the `if (recurrentEl) …` line, add:

```js
      var audienceChecked = form.querySelector('[name=audience]:checked');
      var isGroups = audienceChecked && audienceChecked.value === 'groups';
      if (groupsEl) groupsEl.style.display = isGroups ? '' : 'none';
```

- the change listener's condition becomes `e.target.name === 'event_type' || e.target.name === 'unavailability' || e.target.name === 'audience'`.

- [ ] **Step 5: Markers for editors**

In `htmx_calendar/rendering.py`, add the imports `from .permissions import ACTION_EDIT_EVENT` and `from .permissions import can` (sorted), and in `grid_context`, before `return ctx`, add `ctx["cal_can_edit"] = can(request.user, ACTION_EDIT_EVENT, calendar)`.

- `components/monthly_day_events.html`: in the `<li …>` line, right after the `{% if e.status != "published" %} data-cal-status="{{ e.status }}"{% endif %}` part, insert `{% if cal_can_edit and e.event.audience %} data-cal-audience="{{ e.event.audience }}"{% endif %}`.
- `components/weekly_grid.html` and `components/daily_grid.html`: in each of the two event `<a …>` elements, after its `data-cal-status` line, add a line with the same indentation: `{% if cal_can_edit and ev.occ.event.audience %}data-cal-audience="{{ ev.occ.event.audience }}"{% endif %}` (with `seg` instead of `ev` in the fallback element).

Run: `grep -c "data-cal-audience" htmx_calendar/templates/htmx_calendar/components/monthly_day_events.html htmx_calendar/templates/htmx_calendar/components/weekly_grid.html htmx_calendar/templates/htmx_calendar/components/daily_grid.html`
Expected: `1`, `2`, `2` (use `rtk proxy grep -c …` if the hook condenses the output).

In `event_detail.html`, after the `{% if event_labels %}…{% endif %}` block, add:

```django
    {% if can_edit and event.audience %}
      <p data-cal-event-audience>
        {% trans "Visible to:" %}
        {% if event.audience == "authenticated" %}{% trans "logged-in users" %}{% else %}{{ event.audience_groups.all|join:", " }}{% endif %}
      </p>
    {% endif %}
```

Append to `htmx_calendar/static/htmx_calendar/htmx_calendar.css`:

```css
/* Events with an audience of their own, as editors see them. */
[data-cal-audience] {
  outline: 1px dashed currentColor;
  outline-offset: -2px;
}
```

- [ ] **Step 6: Admin**

In `htmx_calendar/admin.py`, `EventAdmin`: `list_filter = ("site", "audience")` and add `filter_horizontal = ("audience_groups",)`.

- [ ] **Step 7: French translations**

From `htmx_calendar/` (the app directory, which holds `locale/`):

Run: `../.venv/bin/python ../manage.py makemessages -l fr --settings=sandbox.plain.settings`

In `htmx_calendar/locale/fr/LC_MESSAGES/django.po`, fill every new empty `msgstr` and check every `#, fuzzy` entry (correct it, then remove the flag), using:

| msgid | msgstr |
|---|---|
| Same as the calendar | Comme le calendrier |
| Logged-in users | Utilisateurs connectés |
| Chosen groups | Groupes choisis |
| who can see this event | qui peut voir cet événement |
| groups | groupes |
| Groups | Groupes |
| Used when only chosen groups may see the event. | Utilisé lorsque seuls les groupes choisis peuvent voir l’événement. |
| Choose at least one group. | Choisissez au moins un groupe. |
| Visible to: | Visible par : |
| logged-in users | utilisateurs connectés |

("Visible par :" has a no-break space, U+00A0, before the colon.) For any other untranslated entry, write natural French in the file's style (typographic apostrophe ’).

Run: `../.venv/bin/python ../manage.py compilemessages -l fr --settings=sandbox.plain.settings`, then return to the repository root.

- [ ] **Step 8: Run the tests**

Run: `.venv/bin/python -m pytest tests/core/test_audience_form.py tests/core/test_event_form_rendering.py tests/core/test_label_form.py -q`
Expected: all pass.

Run: `make test`
Expected: both suites pass.

- [ ] **Step 9: Commit**

```bash
git add -A htmx_calendar tests
git commit -m "feat: edit an event's audience; editors see who can see it"
```

---

### Task 4: Docs and the final checks

**Files:**
- Modify: `README.md`, `CHANGELOG.md`

- [ ] **Step 1: README**

At the end of section 5 ("Permissions"), add:

````markdown
### Who can see an event

By default an event is exactly as visible as its calendar. An event can be
given an audience of its own in the event form or the admin, which narrows
that: **Logged-in users**, or **Chosen groups** (logged-in users in at least
one of the event's groups). Users who may edit the calendar see every event,
with restricted ones marked. Outside its audience an event leaves no trace:
it is not in the grids, the "+N more" counts or the legend, and its URLs
answer 404.

The policy decides, with two methods you can override:

- `visible_memberships(user, calendar, memberships)` receives a queryset of
  the calendar's `EventInCalendar` rows and returns those `user` may see.
  The default applies `visible_statuses` and the audience rule above; return
  a narrowed queryset for any other rule.
- `audience_groups(calendar)` returns the groups the event form offers
  ("Chosen groups" appears only when it returns at least one). The default
  is every group; on a project with several sites, return each site's own:

```python
from django.contrib.auth.models import Group

from htmx_calendar.policy import DefaultPolicy


class SitePolicy(DefaultPolicy):
    def audience_groups(self, calendar):
        return Group.objects.filter(name__startswith=f"{calendar.site.domain}:")
```
````

Also in section 8 ("Labels"), after the sentence saying the legend appears only when the calendar has labels, add: "It lists only labels carried by at least one event the visitor can see."

- [ ] **Step 2: CHANGELOG**

In `[Unreleased]`:

- "### Added":

```markdown
- **Event audiences**: an event is as visible as its calendar unless it has
  an audience of its own — logged-in users, or chosen groups — set in the
  event form or the admin. Outside its audience an event leaves no trace.
  Policies gain `visible_memberships(user, calendar, memberships)` and
  `audience_groups(calendar)`, both with defaults.
```

- "### Breaking":

```markdown
- The grid builders (`get_monthly_context` and the others) take
  `memberships=` (the calendar's memberships the viewer may see) instead of
  `statuses=`, and `occurrences_for_calendar_between` takes `memberships=`
  instead of `include_statuses=`. Without it they show published events
  without an audience of their own.
- The legend lists only labels carried by at least one event the visitor
  can see, so categories no event uses no longer appear.
```

- "### Upgrading (multi_site)": add a step before "Run `migrate`" (renumber the following steps): if the sites use groups for event audiences, override `audience_groups(calendar)` in their policy so each site's form offers only its own groups.

- [ ] **Step 3: Final checks**

Run: `make test`
Expected: both suites pass.

Run: `.venv/bin/python manage.py makemigrations --check --dry-run --settings=sandbox.plain.settings`
Expected: `No changes detected`.

Run: `make check-sandbox`
Expected: `Sandbox OK` twice (run `make migrate` first if it fails on a missing column).

- [ ] **Step 4: Commit**

```bash
git add README.md CHANGELOG.md
git commit -m "docs: event audiences and the visibility policy"
```

---

## Noticed while planning, not in this plan

- The legend's "used labels" lookup loads the labels of every visible event of the calendar on each render (one query per provider); fine for hundreds of events, worth a dedicated provider method if a calendar grows to many thousands.
- The yearly view renders no events, so visibility does not change it beyond the legend.
- The host API spec (a blog post as an event) can pass an audience through, since it lives on the event.
