# Spec: Core App State

## What Works

### Views
All four views are functional with HTMX navigation:
- `monthly_view` → `calendrier/monthly_calendar.html` (full page) or `components/monthly_grid.html` (HTMX swap)
- `weekly_view` → same pattern
- `daily_view` → same pattern
- `yearly_view` → same pattern

HTMX detection uses a direct header check (`request.headers.get("HX-Request") == "true"`);
no `django-htmx` dependency needed.

### Add / Edit / Delete
- HTMX modal form (`modal_form.html`) with `django-recurrence` widget
- `add_event_view`, `edit_event_view`, `delete_event_view` all functional
- Staff get `PUBLISHED` status automatically; others get `PENDING`
- Edit modal pre-populates all fields including recurrence

### Service Layer (`services.py`)
Clean, reusable context builders:
```python
get_monthly_context(calendar, year, month) -> dict
get_weekly_context(calendar, year, week) -> dict
get_daily_context(calendar, year, month, day) -> dict
get_yearly_context(calendar, year) -> dict
```
These are the same functions used by views, CMS plugins, and Wagtail.

### Frontend
- **Vanilla JS only** — Alpine.js was removed; no frontend framework dependency
- `calendrier.js`: dropdown, duration picker, event form show/hide logic
- `calendrier.css`: component styles with CSS custom properties on `.calendrier-root`

### Tests
Unit tests in `calendrier/tests/` cover:
- `test_models.py`, `test_services.py`, `test_views.py`
- `test_forms.py`, `test_permissions.py`, `test_calendar_utils.py`
- `test_cms_plugins.py`, `test_wagtail.py`

## Known Gaps

### `EventOccurrenceOverride` — no UI
Model and service exist; overrides (cancel / reschedule occurrence) are applied during
`occurrences_for_calendar_between`, but there's no view or form to create them.

### `EventCategory` — no UI
Model exists, service passes categories through to `Occurrence`, but no filtering UI.

### `Event.photo` — not displayed
`photo = models.ImageField(...)` on Event is stored but not rendered in any template.

### Stub views return 501
`daily_swap_day`, `weekly_swap_day`, `monthly_swap_day`, `yearly_swap_month` all return
`HttpResponse("Not Implemented", status=501)`. These are meant for individual-day swaps
within a weekly grid, etc.

### `django_cotton` is a required loader
The component templates (`components/*.html`) use django-cotton syntax (`<c-component />`).
Any project using the default templates must add `django_cotton.cotton_loader.Loader`
to `TEMPLATES[0]["OPTIONS"]["loaders"]`. This is not documented clearly and could surprise
new integrators.

**Recommended fix:** ship fallback templates that don't use django-cotton, or document it
as a firm requirement in the README.

### `crispy-forms` template pack
The test settings use `crispy_bootstrap5` but:
- `saint_laurent_s3` uses `crispy_bootstrap4`
- `multi_site` uses `crispy_tailwind`

The package should either document that any pack works, or make the form rendering
template pack configurable (e.g. via a `CALENDRIER_CRISPY_PACK` setting).

### Rename `calendrier` → `htmx_calendar`
The current app label is `calendrier` (French placeholder). Pre-PyPI, this should be
renamed to `htmx_calendar`. Migration strategy:

```python
# In a RunSQL data migration:
UPDATE django_migrations
SET app = 'htmx_calendar'
WHERE app = 'calendrier';
```

All `{% url 'calendrier:...' %}` tags, `reverse('calendrier:...')` calls, and
`include('calendrier.urls', namespace='calendrier')` references must be updated in
both host projects.
