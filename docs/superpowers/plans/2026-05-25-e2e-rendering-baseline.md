# E2E Rendering Baseline Tests — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add structural E2E rendering tests to `saint_laurent_s3` that verify the calendar grid is rendered correctly, giving us a regression baseline before the cotton-removal refactor (#14, #15).

**Architecture:** One new test file alongside the existing E2E suite. Checks are intentionally high-level — grid containers, `<time>` cells, `<header>` presence, and a published event appearing in the grid — so they survive template restructuring without needing updates.

**Tech Stack:** Playwright (via the `playwright` Docker service), pytest-django, `@pytest.mark.e2e`

---

## File Structure

- **Modify:** `saint_laurent_s3/tests/e2e/conftest.py` — add `e2e_published_event` fixture
- **Create:** `saint_laurent_s3/tests/e2e/test_calendar_rendering.py`

---

### Task 1: Add `e2e_published_event` fixture to conftest

**Files:**
- Modify: `saint_laurent_s3/tests/e2e/conftest.py`

The fixture creates a published event on a fixed date (2026-03-15) so rendering tests can navigate to a known month and assert the event appears.

- [ ] **Step 1: Add the fixture**

Open `saint_laurent_s3/tests/e2e/conftest.py` and append:

```python
from datetime import datetime

from django.utils import timezone
from recurrence import Recurrence

from calendrier.models import Event, EventInCalendar

@pytest.fixture
def e2e_published_event(e2e_calendar):
    """A published event on 2026-03-15 linked to e2e_calendar."""
    dtstart = timezone.make_aware(datetime(2026, 3, 15, 10, 0))
    event = Event.objects.create(
        site=e2e_calendar.site,
        title="Baseline Rendering Test Event",
        dtstart=dtstart,
        duration=60,
        recurrences=Recurrence(rdates=[dtstart]),
    )
    EventInCalendar.objects.create(
        event=event,
        calendar=e2e_calendar,
        status=EventInCalendar.Status.PUBLISHED,
    )
    return event
```

- [ ] **Step 2: Verify the fixture is importable**

```bash
docker compose -f local.yml run --rm playwright python -c "
import django, os
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings.test'
django.setup()
print('OK')
"
```

Expected: `OK` with no import errors.

---

### Task 2: Create `test_calendar_rendering.py` — standalone views

**Files:**
- Create: `saint_laurent_s3/tests/e2e/test_calendar_rendering.py`

- [ ] **Step 1: Create the file with helper URLs and the monthly test**

```python
"""Structural rendering baseline tests for the calendar.

Checks are intentionally high-level: grid container, header, time cells,
and a published event appearing in the grid.
These tests must pass on the current (cotton) templates and keep passing
after the cotton-removal refactor.
"""
from datetime import date

import pytest
from playwright.sync_api import Page, expect


# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------

def monthly_url(live_server, slug, year=2026, month=3):
    return f"{live_server.url}/calendrier/{slug}/monthly/{year}/{month}/"


def weekly_url(live_server, slug, year=2026, week=11):
    # ISO week 11 of 2026 contains 2026-03-15
    return f"{live_server.url}/calendrier/{slug}/weekly/{year}/{week}/"


def daily_url(live_server, slug, year=2026, month=3, day=15):
    return f"{live_server.url}/calendrier/{slug}/daily/{year}/{month}/{day}/"


def yearly_url(live_server, slug, year=2026):
    return f"{live_server.url}/calendrier/{slug}/yearly/{year}/"


# ---------------------------------------------------------------------------
# Standalone view tests
# ---------------------------------------------------------------------------

@pytest.mark.e2e
def test_monthly_grid_container_present(live_server, page: Page, e2e_calendar):
    """Monthly grid container div is present with the correct ID."""
    page.goto(monthly_url(live_server, e2e_calendar.slug))
    expect(page.locator(f"#{e2e_calendar.slug}-monthly-grid")).to_be_attached()


@pytest.mark.e2e
def test_monthly_grid_has_header(live_server, page: Page, e2e_calendar):
    """Monthly grid renders a header element (navigation + mode toggle)."""
    page.goto(monthly_url(live_server, e2e_calendar.slug))
    expect(
        page.locator(f"#{e2e_calendar.slug}-monthly-grid header")
    ).to_be_attached()


@pytest.mark.e2e
def test_monthly_grid_has_day_cells(live_server, page: Page, e2e_calendar):
    """Monthly grid renders day cells with datetime attributes."""
    page.goto(monthly_url(live_server, e2e_calendar.slug))
    # Each day cell contains a <time datetime="YYYY-MM-DD"> element
    cells = page.locator(
        f"#{e2e_calendar.slug}-monthly-grid time[datetime]"
    )
    assert cells.count() > 0, "No <time datetime> elements found in monthly grid"


@pytest.mark.e2e
def test_monthly_grid_shows_published_event(
    live_server, page: Page, e2e_published_event, e2e_calendar
):
    """A published event appears somewhere in the monthly grid."""
    page.goto(monthly_url(live_server, e2e_calendar.slug))
    expect(
        page.locator(f"#{e2e_calendar.slug}-monthly-grid")
        .get_by_text("Baseline Rendering Test Event")
    ).to_be_attached()


@pytest.mark.e2e
def test_weekly_grid_container_present(live_server, page: Page, e2e_calendar):
    """Weekly grid container div is present with the correct ID."""
    page.goto(weekly_url(live_server, e2e_calendar.slug))
    expect(page.locator(f"#{e2e_calendar.slug}-weekly-grid")).to_be_attached()


@pytest.mark.e2e
def test_weekly_grid_has_header(live_server, page: Page, e2e_calendar):
    """Weekly grid renders a header element."""
    page.goto(weekly_url(live_server, e2e_calendar.slug))
    expect(
        page.locator(f"#{e2e_calendar.slug}-weekly-grid header")
    ).to_be_attached()


@pytest.mark.e2e
def test_daily_grid_container_present(live_server, page: Page, e2e_calendar):
    """Daily grid container div is present with the correct ID."""
    page.goto(daily_url(live_server, e2e_calendar.slug))
    expect(page.locator(f"#{e2e_calendar.slug}-daily-grid")).to_be_attached()


@pytest.mark.e2e
def test_daily_grid_has_header(live_server, page: Page, e2e_calendar):
    """Daily grid renders a header element."""
    page.goto(daily_url(live_server, e2e_calendar.slug))
    expect(
        page.locator(f"#{e2e_calendar.slug}-daily-grid header")
    ).to_be_attached()


@pytest.mark.e2e
def test_yearly_grid_container_present(live_server, page: Page, e2e_calendar):
    """Yearly grid container div is present with the correct ID."""
    page.goto(yearly_url(live_server, e2e_calendar.slug))
    expect(page.locator(f"#{e2e_calendar.slug}-yearly-grid")).to_be_attached()


@pytest.mark.e2e
def test_yearly_grid_has_header(live_server, page: Page, e2e_calendar):
    """Yearly grid renders a header element."""
    page.goto(yearly_url(live_server, e2e_calendar.slug))
    expect(
        page.locator(f"#{e2e_calendar.slug}-yearly-grid header")
    ).to_be_attached()
```

- [ ] **Step 2: Run standalone tests — expect all green**

```bash
docker compose -f local.yml run --rm playwright pytest tests/e2e/test_calendar_rendering.py -m e2e -v
```

Expected: all 10 tests pass.

- [ ] **Step 3: Smoke-test the safety net — confirm tests catch a broken grid**

Temporarily comment out the `{% include "components/monthly_grid.html" %}` line in
`calendrier/templates/calendrier/monthly_calendar.html`, run just the monthly tests,
confirm they fail, then revert.

```bash
# After temporarily breaking the template:
docker compose -f local.yml run --rm playwright pytest tests/e2e/test_calendar_rendering.py::test_monthly_grid_container_present -v
```

Expected: FAIL with "locator not attached". Revert the template change.

---

### Task 3: Add CMS plugin rendering tests

**Files:**
- Modify: `saint_laurent_s3/tests/e2e/test_calendar_rendering.py` — append CMS section

- [ ] **Step 1: Append CMS tests to the file**

```python
# ---------------------------------------------------------------------------
# CMS plugin tests
# ---------------------------------------------------------------------------

@pytest.mark.e2e
def test_cms_plugin_monthly_grid_present(
    live_server, page: Page, cms_calendar_page, e2e_calendar
):
    """CalendarPlugin renders a monthly grid inside a CMS page."""
    url = f"{live_server.url}{cms_calendar_page.get_absolute_url(language='fr')}"
    page.goto(url)
    expect(page.locator(f"#{e2e_calendar.slug}-monthly-grid")).to_be_attached()


@pytest.mark.e2e
def test_cms_plugin_monthly_grid_has_header(
    live_server, page: Page, cms_calendar_page, e2e_calendar
):
    """CalendarPlugin renders a header inside the monthly grid."""
    url = f"{live_server.url}{cms_calendar_page.get_absolute_url(language='fr')}"
    page.goto(url)
    expect(
        page.locator(f"#{e2e_calendar.slug}-monthly-grid header")
    ).to_be_attached()


@pytest.mark.e2e
def test_cms_plugin_monthly_grid_has_day_cells(
    live_server, page: Page, cms_calendar_page, e2e_calendar
):
    """CalendarPlugin monthly grid contains day cells with datetime attributes."""
    url = f"{live_server.url}{cms_calendar_page.get_absolute_url(language='fr')}"
    page.goto(url)
    cells = page.locator(f"#{e2e_calendar.slug}-monthly-grid time[datetime]")
    assert cells.count() > 0, "No <time datetime> elements in CMS plugin monthly grid"


@pytest.mark.e2e
def test_cms_plugin_shows_published_event(
    live_server, page: Page, cms_calendar_page, e2e_published_event, e2e_calendar
):
    """A published event appears in the calendar rendered by the CMS plugin."""
    url = f"{live_server.url}{cms_calendar_page.get_absolute_url(language='fr')}"
    page.goto(url)
    expect(
        page.locator(f"#{e2e_calendar.slug}-monthly-grid")
        .get_by_text("Baseline Rendering Test Event")
    ).to_be_attached()
```

- [ ] **Step 2: Run full suite — expect all 14 tests green**

```bash
docker compose -f local.yml run --rm playwright pytest tests/e2e/test_calendar_rendering.py -m e2e -v
```

Expected: 14 tests pass.

---

### Task 4: Commit

**Files:**
- `saint_laurent_s3/tests/e2e/conftest.py`
- `saint_laurent_s3/tests/e2e/test_calendar_rendering.py`

- [ ] **Step 1: Commit in `saint_laurent_s3`**

```bash
git add tests/e2e/conftest.py tests/e2e/test_calendar_rendering.py
git commit -m "test(e2e): add structural rendering baseline tests for calendar (#20)"
```

- [ ] **Step 2: Close issue #20 on GitHub**

```bash
gh issue close 20 --repo taut-and-yare/django-htmx-calendar \
  --comment "Implemented in saint_laurent_s3 tests/e2e/test_calendar_rendering.py"
```
