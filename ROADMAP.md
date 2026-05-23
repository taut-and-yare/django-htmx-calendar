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
| Add / edit / delete event (HTMX modal) | ✅ | Staff-only edit |
| Recurring events via django-recurrence | ✅ | |
| Per-calendar event status workflow | ✅ | draft → pending → published → rejected |
| Pluggable permission system | ✅ | `CALENDRIER_PERMISSION_CHECK` setting |
| EventOccurrenceOverride (cancel / reschedule) | 🚧 | Model + service exist, no UI |
| EventCategory filtering in UI | 🚧 | Model + service exist, no UI |
| Event photo (ImageField) | 🚧 | Stored, not displayed |
| Drop `django_cotton` as a hard dependency | ❌ | Currently required for component templates |
| Clarify / pin crispy-forms template pack | ❌ | Inconsistent across integrations |
| Rename app label `calendrier` → `htmx_calendar` | ❌ | Requires data migration |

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
| `calendrier` in INSTALLED_APPS | ✅ | |
| Standalone `/calendrier/` URLs accessible | ✅ | |
| Custom permission check wired | ✅ | via `CALENDRIER_PERMISSION_CHECK` |
| `StagesCalendar` Wagtail Page (hardcoded slug) | 🚧 | Hardcoded `CALENDAR_SLUG = "stages"`, not editor-configurable |
| `CalendarChooserBlock` defined | 🚧 | Defined but not used in any StreamField |
| `CalendarSnippetViewSet` registered | 🚧 | Defined; Wagtail Site vs Django Site scoping unverified |
| Generic `CalendarPage` (editor-configurable) | ❌ | No Wagtail Page model with calendar chooser |
| `CalendarBlock` in StreamField | ❌ | `CalendarChooserBlock` not wired |
| Stale import in test_calendar_edit.py | ❌ | Should import from `calendrier.models` |

## Template Tag Rendering

| Item | Status | Notes |
|---|---|---|
| `{% range %}` utility tag | ✅ | Internal use only |
| `{% render_calendar %}` inclusion tag | ❌ | Not implemented |
| Demo in saint_laurent_s3 or multi_site | ❌ | |

## Pre-PyPI Checklist

- [ ] Rename `calendrier` → `htmx_calendar`
- [ ] Drop or make optional: `django_cotton` template loader
- [ ] Pin / clarify crispy-forms pack dependency
- [ ] `{% render_calendar %}` template tag
- [ ] CMS plugin: `default_view` respected
- [ ] Wagtail: `CalendarPage` generic page type
- [ ] Full test coverage for CMS and Wagtail paths
- [ ] CI (GitHub Actions)
- [ ] Changelog finalized
- [ ] License headers
