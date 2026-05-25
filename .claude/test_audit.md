# Test Suite Audit — django-htmx-calendar

_Last audited: 2026-05-21_

## Coverage by Module

| Module | Coverage | Notes |
|--------|----------|-------|
| `services.py` | ~95% | Excellent — overrides, cancellations, bounds, window edge cases all covered |
| `forms.py` | ~90% | Very good |
| `permissions.py` | ~85% | Strong; one gap: `edit_event_view` POST check not tested |
| `calendar_utils.py` | ~80% | Internal helpers untested (see below) |
| `models.py` | ~80% | Two model `clean()` constraints not tested |
| `views.py` | ~65% | Read views well covered; edit/delete weak |
| `admin.py` | 0% | No tests at all |
| HTMX swap stubs | N/A | Not implemented yet |

## Test Separation

Package tests are clean — no multi_site imports, no site-specific assumptions. All fixtures
(`django_site1`, `event_factory`, `site_editor`) are generic and self-contained. The package
can be tested in full isolation. ✓

## Critical Gaps

### 1. `edit_event_view` POST — permission not tested
The view calls `check_permission(request.user, calendar, ACTION_EDIT_EVENT)` inline on POST,
but no test verifies a non-staff user receives a 403.

### 2. `EventInCalendar.clean()` — cross-site constraint not tested
`clean()` enforces `event.site == calendar.site`. No test creates an `EventInCalendar` linking
a site-1 event to a site-2 calendar to verify the `ValidationError`.

### 3. `EventInCalendarCategory.clean()` — same-calendar constraint not tested
`clean()` enforces `membership.calendar == category.calendar`. No test violates this.

### 4. `delete_event_view` — no tests
Decorator is wired (`@calendar_permission_required(ACTION_DELETE_EVENT)`), logic exists,
but zero unit tests (permission check, success, wrong-calendar 404).

### 5. Site isolation — three views missing
`monthly_view` has a wrong-site 404 test. `daily_view`, `weekly_view`, and `yearly_view`
do not.

## Medium Priority Gaps

- **Recurrence with `RRULE`**: all tests use `Recurrence(rdates=[...])`, none use actual
  RRULE (daily/weekly/monthly rules), which is the common real-world case.
- **Timezone edge cases**: DST transitions; events spanning a timezone boundary.
- **Form validation edge cases**: zero or negative duration; `dtstart` in the past;
  `dtstart` with microseconds (precision loss via `DateTimeField`).
- **Override precedence**: `is_cancelled=True` + `new_start` set simultaneously — confirm
  `new_start` is ignored (not just assumed by reading the code).
- **`datetime_to_year_week`**: utility function has no dedicated test.
- **Internal helpers** (`_clip_occurrence_to_day`, `_to_slot_index`, `_to_slot_span`):
  tested only implicitly via `add_timegrid_context`; worth direct unit tests for edge cases.

## Low Priority

- `admin.py` (`CalendarAdmin`, `EventAdmin`): at minimum a smoke test for list display.
- Some view tests construct `Calendar`/`Event` inline instead of using `event_factory`.
- `context_processor`: test what happens when `CALENDRIER_BASE_TEMPLATE` is unset.

## Recommended Tests to Add (ordered)

1. `test_edit_event_view_post_permission_denied` — non-staff POST → 403
2. `test_event_in_calendar_cross_site_raises_validation_error`
3. `test_event_in_calendar_category_wrong_calendar_raises_validation_error`
4. `test_delete_event_view_permission_required`, `_deletes_event`, `_wrong_calendar_404`
5. Site isolation for `daily_view`, `weekly_view`, `yearly_view`
6. RRULE-based recurrence in `test_services.py`
7. `datetime_to_year_week` unit test
8. Timezone / DST tests for services and form
