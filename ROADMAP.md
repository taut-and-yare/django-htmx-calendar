# Roadmap

This is a living document. Items are grouped by theme, not by sprint.
See GitHub Issues for granular tasks and acceptance criteria.

## Status Legend

- ✅ Done / working in at least one integration
- 🚧 Partial / fragile / PoC-only
- ❌ Not yet started

---

## Core App

| Item | Status | Notes |
|---|---|---|
| Monthly / weekly / daily / yearly views | ✅ | Full HTMX navigation working |
| HTMX prev/next/mode navigation | ✅ | Vanilla JS, no Alpine.js |
| Add / edit / delete event (HTMX modal) | ✅ | Permission-checked; forms are fetched into the modal on demand |
| Read-only event summary (HTMX modal) | ✅ | Occurrence date and time, location, description, photo; Edit button for editors |
| Recurring events via django-recurrence | ✅ | |
| Per-calendar event status workflow | ✅ | draft → pending → published → rejected; new events are published when the user may publish |
| Pluggable permission system | ✅ | `CALENDRIER_PERMISSION_CHECK` setting, `{% calendar_can %}` template tag |
| EventOccurrenceOverride (cancel / reschedule) | 🚧 | Model + service exist, no UI |
| EventCategory filtering in UI | 🚧 | Model + service exist, no UI |
| Event photo (ImageField) | ✅ | Uploaded in the add/edit form, shown in the event summary |
| Per-day / per-month HTMX swap endpoints | ❌ | URLs exist but return 501; grids refresh as a whole |
| Drop `django_cotton` as a hard dependency | ❌ | Declared as a dependency since 0.3.1; may become optional later |
| Clarify / pin crispy-forms template pack | ❌ | Inconsistent across integrations |
| Rename app label `calendrier` → `htmx_calendar` | ✅ | Migration 0010 renames tables and content types |

## DjangoCMS Integration

| Item | Status | Notes |
|---|---|---|
| `CalendarPlugin` model + form | ✅ | `calendar`, `default_view`, `css_class` fields |
| Site isolation (3 layers) | ✅ | form filter + model clean + permission check |
| Monthly grid rendered via plugin | ✅ | Tested with E2E |
| HTMX navigation within CMS page | ✅ | Points to standalone `/calendrier/` URLs |
| Use `default_view` field to choose template | ❌ | Field exists but render always uses monthly |
| Asset injection without per-instance inlining | ❌ | `cms_monthly_calendar.html` inlines CSS+JS on every render |

## Wagtail Integration

| Item | Status | Notes |
|---|---|---|
| `htmx_calendar` in INSTALLED_APPS | ✅ | |
| Standalone `/calendrier/` URLs accessible | ✅ | |
| Custom permission check wired | ✅ | via `CALENDRIER_PERMISSION_CHECK` |
| `StagesCalendar` Wagtail Page (hardcoded slug) | 🚧 | Hardcoded `CALENDAR_SLUG = "stages"`, not editor-configurable |
| `CalendarChooserBlock` defined | 🚧 | Defined but not used in any StreamField |
| `CalendarSnippetViewSet` registered | 🚧 | Defined; Wagtail Site vs Django Site scoping unverified |
| Generic `CalendarPage` (editor-configurable) | ❌ | No Wagtail Page model with calendar chooser |
| `CalendarBlock` in StreamField | ❌ | `CalendarChooserBlock` not wired |
| Stale import in test_calendar_edit.py | ✅ | Imports from `htmx_calendar.models` |

## Template Tag Rendering

| Item | Status | Notes |
|---|---|---|
| `{% range %}` utility tag | ✅ | Internal use only |
| `{% render_calendar %}` inclusion tag | ❌ | Not implemented |
| Demo in saint_laurent_s3 or multi_site | ❌ | |

## Pre-PyPI Checklist

- [x] Rename `calendrier` → `htmx_calendar`
- [ ] Drop or make optional: `django_cotton` template loader (declared as a dependency in 0.3.1)
- [ ] Pin / clarify crispy-forms pack dependency
- [ ] `{% render_calendar %}` template tag
- [ ] CMS plugin: `default_view` respected
- [ ] Wagtail: `CalendarPage` generic page type
- [ ] Full test coverage for CMS and Wagtail paths
- [ ] CI (GitHub Actions)
- [ ] Changelog finalized
- [ ] License headers
