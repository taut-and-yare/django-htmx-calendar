# Template Customization Design

**Date:** 2026-05-23
**Status:** Approved — ready for implementation planning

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
subdirectories (`components/full/`, `components/mini/`). A precompiled Tailwind CSS bundle
ships as a static file — no build tooling required in host projects. Asset loading is the
host project's responsibility via their base template.

---

## 1. Template Structure

### Directory layout

```
calendrier/templates/
  calendrier/
    base.html                          # pure block wiring, no assets
    monthly_calendar.html
    weekly_calendar.html
    daily_calendar.html
    yearly_calendar.html
    cms_monthly_calendar.html          # pure fragment, no asset tags
    modal_form.html

  calendrier/components/
    full/                              # default variant
      monthly_grid.html
      weekly_grid.html
      daily_grid.html
      yearly_grid.html
      header_section.html
      mode_toggle.html
      calendar_label.html
      monthly_table_header.html
      monthly_day.html
      weekly_table_header.html
      yearly_month.html
      prev.html
      next.html
      day_events.html
      event_item.html                  # title + time inline
      event_tooltip.html               # richer popover on click/hover (TBD)

    mini/                              # compact read-only variant
      monthly_grid.html                # no header controls, dots only
      monthly_day.html                 # dot rendering + data-* attributes
      event_item.html                  # dot only
      event_tooltip.html               # tooltip on click/hover
```

The flat `components/*.html` files (cotton versions) are removed. The
`calendrier/templates/components/` directory is deleted.

### `calendrier/base.html`

Reduced to block wiring only — no asset tags, no `{% load static %}`:

```django
{% extends calendrier_base_template %}
{% block dialog_content %}{% block calendrier_dialog_content %}{% endblock %}{% endblock %}
{% block content %}{% block calendrier_content %}{% endblock %}{% endblock %}
```

The `calendrier_extra_head` block (previously used for form media) moves into the
page templates that actually need it (e.g. `monthly_calendar.html`).

### Include pattern

Components are included using string concatenation with `cal_variant`:

```django
{% include "calendrier/components/"|add:cal_variant|add:"/monthly_grid.html" %}
```

Django's `{% include %}` inherits the full template context, so common variables
(`calendar`, `view_mode`, `cal_variant`, etc.) are available in partials without
explicit `with` forwarding. Explicit `with` is used only for loop-local variables.

### Context comments

Every component template carries a one-line comment listing the context variables
it depends on:

```django
{# Context: calendar, view_mode, cal_variant, days, year, month #}
```

### Cotton removal scope

All 13 cotton `<c-...>` calls become `{% include %}` calls. The `<c-monthly-day>`
slot pattern (which passed children as a slot) is replaced by rendering the event list
inline within `monthly_grid.html` and including `event_item.html` per occurrence.

---

## 2. Context Processor

`context_processors.py` is extended to inject `cal_variant` globally:

```python
def calendrier_context(request):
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

---

## 3. CSS Architecture

### Precompiled bundle

A Tailwind build scans `calendrier/templates/**/*.html` and outputs
`calendrier/static/calendrier/calendrier.css`. This file is committed to the
repository and shipped with the package. Host projects link to it without any
Tailwind toolchain.

The build config (`tailwind.config.js`) is a dev-only file, not included in the
package wheel.

### CSS custom properties

All meaningful design tokens are exposed as custom properties on `.calendrier-root`.
The `mini` variant is targeted via `[data-cal-variant="mini"]`:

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
  --cal-today-bg: #7c3aed;
}
```

### `data-cal-*` structural hooks

Key elements carry stable `data-cal-*` attributes alongside Tailwind classes,
giving host projects CSS selectors that survive Tailwind class changes:

| Attribute | Element |
|---|---|
| `data-cal-grid="monthly"` | Grid root `<div>` |
| `data-cal-header` | Header `<header>` |
| `data-cal-day` | Day cell |
| `data-cal-today` | Today's day cell |
| `data-cal-in-month` | Day cell in current month |
| `data-cal-event` | Event `<li>` |
| `data-cal-unavail` | Unavailability event `<li>` |
| `data-cal-variant` | Calendar root `<div>` (value: `full`, `mini`, …) |

The existing `data-cal-dropdown` and `data-cal-dropdown-container` attributes
(used by JS) follow the same convention.

### Root element

The calendar root carries both `class="calendrier-root"` and `data-cal-variant`:

```html
<div class="calendrier-root" data-cal-variant="{{ cal_variant }}">
```

---

## 4. Variant System

### Built-in variants

**`full` (default):** Full-page calendar with header controls (prev/next/today,
mode switcher, add-event button), day cells with inline event title + time,
HTMX modal for add/edit.

**`mini`:** Compact read-only monthly grid. No header controls. No modal. Event
presence shown as dots. Click/hover on a dot shows a tooltip with basic event info
(JS-driven, no server round-trip). Suitable for sidebars, CMS page sections,
Wagtail StreamField blocks.

At launch only `mini/monthly_grid.html`, `mini/monthly_day.html`,
`mini/event_item.html`, and `mini/event_tooltip.html` are needed. Other mini-mode
views (weekly, daily, yearly) are deferred.

### Event representation

Event templates are variant-aware includes within the grid templates:

```django
{% for e in d.events %}
  {% include "calendrier/components/"|add:cal_variant|add:"/event_item.html" with event=e %}
{% endfor %}
```

`event_item.html` carries event data in `data-*` attributes so the JS tooltip
listener can access them without a server round-trip:

```html
<li data-cal-event
    data-cal-event-title="{{ event.title }}"
    data-cal-event-time="{{ event.start|date:'H:i' }}"
    data-cal-event-url="{% url 'calendrier:edit_event' ... %}">
  ...
</li>
```

`event_tooltip.html` is the popover markup, included from within `event_item.html`.
It is separate so host projects can override the tooltip without touching the
dot/title rendering.

`calendrier.js` is extended with a small tooltip listener on `[data-cal-event]`
elements (click for `mini`, hover optional for `full`).

### Variant selection order (highest priority first)

1. CMS plugin `variant` field (per-instance)
2. Wagtail block `variant` parameter (per-instance)
3. `CALENDRIER_VARIANT` setting (global default)
4. Hardcoded default: `"full"`

### CMS plugin changes

`CalendarPluginModel` gains a `variant` field:

```python
variant = models.CharField(
    max_length=32,
    choices=[("full", "Full"), ("mini", "Mini")],
    default="full",
)
```

The `default_view` field (currently ignored) is wired in `render()` to select the
correct context builder and template path. The `css_class` field is kept for
backward compatibility but superseded by `variant` + CSS custom properties.

`render()` injects `cal_variant` into context:

```python
def render(self, context, instance, placeholder):
    ctx = _CTX_FN[instance.default_view](instance.calendar)
    ctx["cal_variant"] = instance.variant
    context.update(ctx)
    return context
```

### Wagtail block changes

`CalendarChooserBlock` gains a `variant` `ChoiceBlock` parameter that passes
`cal_variant` into the block's render context the same way.

### Custom variants

A host project adds a variant by:

1. Creating `templates/calendrier/components/myvariant/monthly_grid.html`
   (and any other templates it needs).
2. Setting `CALENDRIER_VARIANT = "myvariant"` in `settings.py`, or selecting it
   per CMS plugin instance.

No registration step. Django's template loader resolves the path.

---

## 5. Asset Injection

Assets are the **host project's responsibility**. There is no inline asset injection
in plugin templates.

### Host project base template

```django
{% load static %}
<link rel="stylesheet" href="{% static 'calendrier/calendrier.css' %}">
<script src="{% static 'calendrier/calendrier.js' %}" defer></script>
```

One inclusion in the base template covers all use cases: full-page views, CMS
plugin embeds, Wagtail blocks, and template tag renders.

### `calendrier/base.html`

Extends `calendrier_base_template` (the host's base), which already carries the
assets. No asset tags needed.

### `cms_monthly_calendar.html`

Pure fragment — no `<link>`, no `<script>`. Works correctly whether the CMS page
is a full server render or a HTMX partial load, because assets come from the
surrounding shell.

### HTMX fragment responses

Fragment responses (returned by the calendar views on HTMX requests) contain only
grid HTML — no asset tags. Assets are already loaded from the initial page load.

### `{% render_calendar %}` template tag (future)

The tag renders a grid fragment. It does not emit asset tags. The host template is
responsible. The tag's docstring makes this explicit.

---

## 6. Documentation

### README additions

A **"Template Customization"** section with four sub-sections:

1. **Setup** — two-step: add assets to base template, mount URL patterns. Separate
   code blocks for standalone, DjangoCMS, and Wagtail.

2. **CSS custom properties** — reference table of all `--cal-*` variables, defaults,
   and what they control. Example override block. Note on `data-cal-*` selectors.

3. **Overriding templates** — path-shadowing explanation. Full list of overrideable
   template paths. Notes distinguishing page templates (extend base) from HTMX
   fragment templates (standalone partials).

4. **Variants** — `CALENDRIER_VARIANT` setting, built-in variants, creating a custom
   variant, per-instance control via CMS plugin / Wagtail block.

### `CHANGELOG.md` breaking change notice

The cotton removal is a **breaking change** for any project that added the cotton
loader to `TEMPLATES`. The changelog entry documents:

- What changed: `components/*.html` removed; paths moved to
  `components/full/*.html`; cotton loader no longer needed.
- What to remove: `django_cotton.cotton_loader.Loader` from `TEMPLATES` settings.
- What to update: any host-project templates that directly included
  `components/foo.html` must update to `components/full/foo.html`.

---

## Out of Scope

- `{% render_calendar %}` template tag implementation (separate spec exists:
  `docs/specs/04-templatetag-rendering.md`).
- Rename `calendrier` → `htmx_calendar` (separate roadmap item).
- `EventOccurrenceOverride` UI, `EventCategory` filtering UI, `Event.photo` display.
- `mini` variants for weekly, daily, yearly views.
- `event_tooltip.html` markup and JS implementation beyond the data-attribute
  contract (TBD).

---

## Acceptance Criteria

- [ ] All `<c-...>` cotton calls replaced with `{% include %}` in all templates
- [ ] `components/*.html` (flat, cotton versions) deleted
- [ ] `components/full/` contains all current component templates
- [ ] `components/mini/monthly_grid.html`, `monthly_day.html`, `event_item.html`,
      `event_tooltip.html` exist and render a compact dot-calendar
- [ ] `cal_variant` injected by context processor, defaults to `"full"`
- [ ] `CALENDRIER_VARIANT` setting respected
- [ ] `calendrier/base.html` contains no asset tags
- [ ] `cms_monthly_calendar.html` contains no asset tags
- [ ] CSS custom properties cover all tokens listed in Section 3
- [ ] `data-cal-*` attributes present on all structural elements listed in Section 3
- [ ] `CalendarPluginModel` has `variant` field with migration
- [ ] CMS plugin `render()` respects `default_view` and `variant`
- [ ] Wagtail block exposes `variant` parameter
- [ ] Precompiled `calendrier.css` rebuilt to include all new template classes
- [ ] `calendrier.js` includes tooltip listener for `[data-cal-event]`
- [ ] README "Template Customization" section written
- [ ] CHANGELOG breaking change entry written
- [ ] Existing tests pass; new tests cover mini variant render and CMS plugin
      `default_view` / `variant` fields
