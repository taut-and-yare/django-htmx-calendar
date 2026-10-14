# Template Customization Design

**Date:** 2026-05-23 (revised 2026-05-27)
**Status:** Superseded in part by `2026-10-13-clean-base-design.md`, which removes cotton with flat paths under `htmx_calendar/components/` (no `full/` directory). The rest (variants, CSS custom properties, `data-cal-*` hooks, asset injection) is input to the rendering spec and is not approved for implementation as written.
**Scope:** Plan 1 of 2. Covers cotton removal and template restructure only.
**Plan 2:** `2026-05-27-event-rendering-design.md` (event rendering + `{% render_calendar %}` tag)

## Goals

- App works out of the box with zero configuration.
- Host projects can theme with CSS custom properties, target structure with `data-cal-*`
  selectors, or fully replace any template by shadowing its path.
- `django-cotton` dependency is eliminated.
- DjangoCMS and Wagtail host projects are first-class citizens.
- Future calendar size variants (full, mini, custom) are supported without structural changes.

## Approach

Path-based `{% include %}` throughout. Every template fragment is overrideable by placing
a file at the same path in the host project's `templates/` directory. Variants live in
subdirectories (`components/full/`, `components/mini/`). The precompiled CSS/JS bundle
ships as a static file — no build tooling required in host projects. Asset loading is the
host project's responsibility via their base template.

---

## 1. Template Structure

### Directory layout

```
htmx_calendar/templates/
  htmx_calendar/
    base.html                          # pure block wiring, no assets
    monthly_calendar.html
    weekly_calendar.html
    daily_calendar.html
    yearly_calendar.html
    cms_monthly_calendar.html          # pure fragment, no asset tags
    modal_form.html

  htmx_calendar/components/
    full/                              # default variant
      monthly_grid.html
      weekly_grid.html
      daily_grid.html
      yearly_grid.html
      header_section.html
      mode_toggle.html
      calendar_label.html
      calendar_page.html
      monthly_table_header.html
      monthly_day.html               # event loop inline (extracted to event_item.html in Plan 2)
      weekly_table_header.html
      yearly_month.html
      prev.html
      next.html
      day_events.html
      event_item.html                # stub in Plan 1; real content in Plan 2
      event_tooltip.html             # stub in Plan 1; real content in Plan 2

    mini/                            # compact read-only variant
      monthly_grid.html              # stub (rendering design deferred to Plan 2)
      monthly_day.html               # stub
      event_item.html                # stub
      event_tooltip.html             # stub
```

The flat `components/*.html` files (cotton versions) are removed. The
`htmx_calendar/templates/components/` directory is deleted at the end of Plan 1.

### `htmx_calendar/base.html`

Reduced to block wiring only — removes `{% load static %}` and asset `<link>`/`<script>` tags.
Assets move to the host project's base template:

```django
{% extends calendrier_base_template %}
{% block extra_head %}{% block calendrier_extra_head %}{% endblock %}{% endblock %}
{% block modal %}
  <dialog id="cal-dialog">
    <div id="dialog">{% block calendrier_dialog_content %}{% endblock %}</div>
  </dialog>
{% endblock modal %}
{% block content %}{% block calendrier_content %}{% endblock %}{% endblock %}
```

### Include pattern

Components are included using string concatenation with `cal_variant`:

```django
{% include "htmx_calendar/components/"|add:cal_variant|add:"/monthly_grid.html" %}
```

Django's `{% include %}` inherits the full template context, so common variables
(`calendar`, `view_mode`, `cal_variant`, etc.) are available in partials without
explicit `with` forwarding. Explicit `with` is used only for loop-local variables.

### Cotton removal scope

All cotton `<c-...>` calls become `{% include %}` calls. The `<c-monthly-day>` slot
pattern (which passed the event list as a child) is dissolved: the event loop stays
inline in `full/monthly_grid.html` for Plan 1. Plan 2 extracts it into `event_item.html`.

### Context comments

Every component template carries a one-line comment listing the context variables
it depends on:

```django
{# Context: calendar, view_mode, cal_variant, days, year, month #}
```

---

## 2. Context Processor

`context_processors.py` gains `cal_variant`:

```python
def calendrier(request):
    from django.conf import settings
    return {
        "calendrier_base_template": getattr(
            settings, "CALENDRIER_BASE_TEMPLATE", "base.html"
        ),
        "cal_variant": getattr(settings, "CALENDRIER_VARIANT", "full"),
    }
```

`CALENDRIER_VARIANT` defaults to `"full"`. Host projects override globally in
`settings.py` or per-instance via the CMS plugin / Wagtail block.

Setting names stay `CALENDRIER_*` — renaming is a separate pre-PyPI breaking change.

---

## 3. CSS Architecture

### Bundle

`htmx_calendar/static/htmx_calendar/htmx_calendar.css` and
`htmx_calendar/static/htmx_calendar/htmx_calendar.js` ship with the package.
No build tooling required in host projects.

### CSS custom properties

All design tokens exposed as custom properties on `.calendrier-root`:

```css
.calendrier-root {
  /* Brand */
  --cal-accent: #3b82f6;
  --cal-accent-hover: #2563eb;
  --cal-today-bg: #3b82f6;
  --cal-today-text: #ffffff;

  /* Surface */
  --cal-bg: #ffffff;
  --cal-bg-muted: #f9fafb;
  --cal-border: #e5e7eb;
  --cal-border-radius: 0.5rem;

  /* Text */
  --cal-text: #111827;
  --cal-text-muted: #6b7280;

  /* Event */
  --cal-event-text: #111827;
  --cal-event-hover: var(--cal-accent);
  --cal-unavail-text: #b91c1c;
  --cal-unavail-hover: #ef4444;

  /* Sizing */
  --cal-cell-min-height: 6rem;
  --cal-font-size: 0.875rem;
}

.calendrier-root[data-cal-variant="mini"] {
  --cal-cell-min-height: 2.5rem;
  --cal-font-size: 0.75rem;
}
```

Host projects override in their own stylesheet:

```css
.calendrier-root {
  --cal-accent: #7c3aed;
}
```

### `data-cal-*` structural hooks

| Attribute | Element |
|---|---|
| `data-cal-grid="monthly"` | Grid root `<div>` |
| `data-cal-header` | Header `<header>` |
| `data-cal-day` | Day cell |
| `data-cal-today` | Today's day cell |
| `data-cal-in-month` | Day cell in current month |
| `data-cal-event` | Event `<li>` (stub in Plan 1; populated in Plan 2) |
| `data-cal-unavail` | Unavailability event `<li>` |
| `data-cal-variant` | Calendar root `<div>` (value: `full`, `mini`, …) |

### Root element

```html
<div class="calendrier-root" data-cal-variant="{{ cal_variant }}" data-cal-grid="monthly">
```

---

## 4. Variant System

### Built-in variants

**`full` (default):** Full-page calendar with header controls, day cells with inline event
rendering, HTMX modal for add/edit.

**`mini`:** Compact read-only monthly grid. Stub templates in Plan 1; real rendering in Plan 2.

### Variant selection order (highest priority first)

1. CMS plugin `variant` field (per-instance)
2. Wagtail block `variant` parameter (per-instance)
3. `CALENDRIER_VARIANT` setting (global default)
4. Hardcoded default: `"full"`

### `get_template_for_mode`

Updated in `views.py` to use namespaced paths and read `CALENDRIER_VARIANT`:

```python
def get_template_for_mode(mode, request):
    variant = getattr(settings, "CALENDRIER_VARIANT", "full")
    if request.headers.get("HX-Request") == "true":
        return f"htmx_calendar/components/{variant}/{mode}_grid.html"
    return f"htmx_calendar/{mode}_calendar.html"
```

### CMS plugin changes

`CalendarPluginModel` gains a `variant` field:

```python
variant = models.CharField(
    max_length=32,
    choices=[("full", "Full"), ("mini", "Mini")],
    default="full",
)
```

`render()` is wired to respect `default_view` and inject `cal_variant`:

```python
_CTX_FN = {
    "monthly": get_monthly_context,
    "weekly": get_weekly_context,
    "daily": get_daily_context,
    "yearly": get_yearly_context,
}

def render(self, context, instance, placeholder):
    ctx = _CTX_FN[instance.default_view](instance.calendar)
    ctx["cal_variant"] = instance.variant
    if instance.css_class:
        ctx["css_class"] = instance.css_class
    context.update(ctx)
    self.render_template = f"htmx_calendar/cms_{instance.default_view}_calendar.html"
    return context
```

New CMS fragment templates needed: `cms_weekly_calendar.html`, `cms_daily_calendar.html`,
`cms_yearly_calendar.html` — each a one-line `{% include %}` of the appropriate grid.

### Wagtail block changes

`CalendarChooserBlock` gains `get_context` and a `variant` `ChoiceBlock` parameter:

```python
def get_context(self, value, parent_context=None):
    ctx = super().get_context(value, parent_context)
    if value:
        variant = (parent_context or {}).get("cal_variant", "full")
        ctx.update(get_monthly_context(value))
        ctx["cal_variant"] = variant
    return ctx
```

---

## 5. Asset Injection

Assets are the **host project's responsibility**. No inline asset injection in plugin
or fragment templates.

### Host project base template

```django
{% load static %}
<link rel="stylesheet" href="{% static 'htmx_calendar/htmx_calendar.css' %}">
<script src="{% static 'htmx_calendar/htmx_calendar.js' %}" defer></script>
```

### `htmx_calendar/base.html`

Extends `calendrier_base_template` (the host's base), which already carries the assets.
No asset tags in `base.html`.

### `cms_monthly_calendar.html`

Pure fragment — no `<link>`, no `<script>`, no `{% load static %}`.

---

## 6. Documentation

### CHANGELOG breaking change notice

- `components/*.html` removed; paths moved to `htmx_calendar/components/full/*.html`
- `django_cotton.cotton_loader.Loader` can be removed from `TEMPLATES` settings
- Host-project templates that directly included `components/foo.html` must update paths

---

## Out of Scope

- Event rendering (`event_item.html`, `event_tooltip.html`, detail modal) — Plan 2
- `{% render_calendar %}` template tag — Plan 2
- `mini` variant real rendering — Plan 2
- Rename `calendrier` settings to `htmx_calendar` — pre-PyPI pass
- `EventOccurrenceOverride` UI, `EventCategory` filtering UI, `Event.photo` display

---

## Acceptance Criteria

- [ ] All `<c-...>` cotton calls replaced with `{% include %}` in all templates
- [ ] `htmx_calendar/templates/components/` (flat cotton directory) deleted
- [ ] `htmx_calendar/components/full/` contains all current component templates
- [ ] `htmx_calendar/components/mini/` has 4 stub templates (no 500 when `CALENDRIER_VARIANT="mini"`)
- [ ] `cal_variant` injected by context processor, defaults to `"full"`
- [ ] `CALENDRIER_VARIANT` setting respected by `get_template_for_mode`
- [ ] `htmx_calendar/base.html` contains no asset tags
- [ ] `cms_monthly_calendar.html` contains no asset tags
- [ ] CSS custom properties block present in `htmx_calendar.css`
- [ ] `data-cal-*` attributes present on structural elements per Section 3 table
- [ ] `CalendarPluginModel` has `variant` field with migration
- [ ] CMS plugin `render()` respects `default_view` and `variant`
- [ ] Wagtail block exposes `variant` parameter via `get_context`
- [ ] `test_views.py` template name assertions updated to new paths
- [ ] Existing tests pass
