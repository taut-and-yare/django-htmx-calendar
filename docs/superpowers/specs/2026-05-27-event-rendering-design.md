# Event Rendering & Template Tag Design

**Date:** 2026-05-27
**Status:** Not approved for implementation as written. Parts were overtaken by 0.3.1: the event summary exists as `event_detail`, and templates check permissions with `{% calendar_can %}`. The rest is input to the rendering spec; see `2026-10-13-clean-base-design.md`, section 7.
**Scope:** Plan 2 of 2. Builds on the clean templates produced by Plan 1.
**Plan 1:** `2026-05-23-template-customization-design.md` (cotton removal + template restructure)

## Goals

- Events in the `full` variant monthly grid render with a hover tooltip and
  permission-aware click behavior (edit modal for editors, detail modal for others).
- A `detail_event_view` provides a read-only HTMX fragment for the detail modal.
- `mini` variant gets real monthly grid rendering (design decided at implementation time).
- `{% render_calendar %}` template tag renders a calendar grid inline without
  requiring a dedicated page; HTMX navigation works when URL routes are mounted.

## Prerequisites

Plan 1 complete: cotton removed, templates restructured, `cal_variant` context variable
injected, `full/` and `mini/` component directories exist.

---

## 1. Permission Context Variable

All calendar views inject `can_edit` into their context:

```python
ctx["can_edit"] = check_permission(request.user, calendar, ACTION_EDIT_EVENT)
```

`check_permission` already exists in `permissions.py`. This is a one-liner addition to
each view's context dict (monthly, weekly, daily, yearly, and the `{% render_calendar %}`
tag). No new imports needed in views — `check_permission` and `ACTION_EDIT_EVENT` are
already imported.

---

## 2. `full/event_item.html`

Renders a single event occurrence as an `<li>`. Carries event data in `data-*` attributes
for the tooltip JS (no server round-trip on hover). Click target is permission-conditional.

```html
{# Context: event (occurrence), calendar, can_edit, cal_variant #}
<li data-cal-event
    data-cal-event-title="{{ event.title }}"
    data-cal-event-time="{{ event.start|date:'H:i' }}"
    {% if event.event.unavailability %}data-cal-unavail{% endif %}
    class="relative group">
  <a {% if can_edit %}
       hx-get="{% url 'htmx_calendar:edit_event' calendar_slug=calendar.slug event_pk=event.event.pk %}"
     {% else %}
       hx-get="{% url 'htmx_calendar:detail_event' calendar_slug=calendar.slug event_pk=event.event.pk %}"
     {% endif %}
     hx-target="#dialog"
     hx-swap="innerHTML"
     onclick="window.dispatchEvent(new CustomEvent('open-modal'))"
     class="flex">
    <p class="flex-auto truncate font-medium
              {% if event.event.unavailability %}text-red-700 group-hover:text-red-500
              {% else %}text-gray-900 group-hover:text-accent{% endif %}">
      {{ event.title }}
    </p>
    {% if event.event.show_time %}
      <time datetime="{{ event.start|date:'c' }}"
            class="ml-3 hidden flex-none text-gray-500 group-hover:text-accent xl:block">
        {{ event.start|date:"H:i" }}
      </time>
    {% endif %}
  </a>
  {% include "htmx_calendar/components/full/event_tooltip.html" %}
</li>
```

`full/monthly_grid.html` replaces its inline event loop with:

```django
{% for e in d.events|slice:":2" %}
  {% include "htmx_calendar/components/full/event_item.html" with event=e %}
{% endfor %}
```

The `+N more` truncation link stays inline in `monthly_grid.html` (not in `event_item.html`).

---

## 3. `full/event_tooltip.html`

A CSS-driven hover popover. No JS for show/hide — uses CSS `:hover` on the parent `<li>`
via `group-hover:` Tailwind utilities (or a `data-cal-tooltip-open` attribute toggled
by `htmx_calendar.js` for click-to-show on touch devices).

```html
{# Context: event (occurrence) — inherited from event_item.html #}
<div data-cal-tooltip
     class="pointer-events-none absolute z-10 hidden group-hover:block
            w-48 rounded-md bg-white p-2 shadow-lg ring-1 ring-black/5 text-xs">
  <p class="font-semibold text-gray-900">{{ event.title }}</p>
  {% if event.event.show_time %}
    <p class="text-gray-500">{{ event.start|date:"H:i" }}</p>
  {% endif %}
</div>
```

The parent `<li>` carries `class="relative group"` — `relative` for tooltip positioning,
`group` so `group-hover:block` on the tooltip div fires on `<li>` hover rather than
requiring the mouse to be directly over the `<a>`.

For touch devices, `htmx_calendar.js` adds a click listener on `[data-cal-event]` that
toggles `data-cal-tooltip-open`; CSS shows `[data-cal-tooltip-open] [data-cal-tooltip]`.

---

## 4. `detail_event_view`

New read-only view returning an HTMX fragment rendered into `#dialog`.

### URL

```python
path(
    "<slug:calendar_slug>/event/<int:event_pk>/detail/",
    views.detail_event_view,
    name="detail_event",
),
```

### View

```python
@require_GET
def detail_event_view(request, calendar_slug, event_pk):
    calendar = get_object_or_404(Calendar, slug=calendar_slug, site=request.site)
    event = get_object_or_404(Event, pk=event_pk, site=request.site)
    return render(request, "htmx_calendar/event_detail_modal.html", {
        "calendar": calendar,
        "event": event,
    })
```

No permission check — the detail view is intentionally public (read-only). Events are
already filtered to the correct site via `site=request.site`.

### Template `htmx_calendar/event_detail_modal.html`

Read-only fragment: title, date/time, optional description, calendar name. Matches
the visual style of `modal_form.html` but contains no form elements.

---

## 5. `mini/` Variant Rendering

Stubs from Plan 1 are replaced with real content. The specific rendering design
(dots vs count badges vs day highlight) is decided at implementation time based on
what looks right in context. Constraints:

- No header controls (no prev/next/mode toggle) — `mini` is display-only
- No add/edit modal trigger
- `data-cal-event` attributes still present for JS tooltip access
- Whether clicking an event indicator opens the detail modal is decided at implementation
  time (tentative yes; depends on how compact cells render)

---

## 6. `{% render_calendar %}` Template Tag

### Signature

```django
{% render_calendar calendar [mode="monthly"] [year=Y] [month=M] [week=W] [day=D] %}
```

### Implementation

```python
@register.simple_tag(takes_context=True)
def render_calendar(context, calendar, mode="monthly", **kwargs):
    variant = context.get("cal_variant") or getattr(settings, "CALENDRIER_VARIANT", "full")
    ctx = _CTX_FN[mode](calendar, **kwargs)
    ctx["cal_variant"] = variant
    ctx["can_edit"] = check_permission(
        context["request"].user, calendar, ACTION_EDIT_EVENT
    )
    template = f"htmx_calendar/components/{variant}/{mode}_grid.html"
    html = render_to_string(template, ctx, request=context.get("request"))
    return mark_safe(html)
```

`_CTX_FN` maps mode strings to `get_*_context` service functions.

### HTMX navigation

The rendered grid's prev/next/mode buttons target `/htmx_calendar/<slug>/` URLs.
Navigation works when `include("htmx_calendar.urls", namespace="htmx_calendar")` is
in the host urlconf. The tag's docstring states this requirement explicitly.

The tag emits no asset tags. The host template is responsible for loading
`htmx_calendar.css` and `htmx_calendar.js`.

---

## 7. JS Changes (`htmx_calendar.js`)

Add a tooltip listener for touch devices (hover already handled by CSS):

```js
document.addEventListener("click", (e) => {
  const item = e.target.closest("[data-cal-event]");
  if (!item) return;
  // Don't intercept the hx-get click on the <a> inside
  if (e.target.closest("a[hx-get]")) return;
  item.toggleAttribute("data-cal-tooltip-open");
});
```

---

## Out of Scope

- `mini` variants for weekly, daily, yearly views
- `event_tooltip.html` rich popover beyond title + time (description, image)
- `{% render_calendar_static %}` (no-HTMX snapshot) — deferred
- Renaming `CALENDRIER_*` settings to `HTMX_CALENDAR_*` — pre-PyPI pass

---

## Acceptance Criteria

- [ ] `full/event_item.html` renders with `data-cal-event`, `data-cal-event-title`,
      `data-cal-event-time` attributes
- [ ] Editor click → edit modal; non-editor click → detail modal (driven by `can_edit`)
- [ ] `full/event_tooltip.html` shows on hover (CSS), toggled on click (JS) for touch
- [ ] `detail_event_view` returns 200 with read-only event info; 404 for wrong site
- [ ] URL `htmx_calendar:detail_event` registered
- [ ] `can_edit` injected in all four calendar views and in `{% render_calendar %}`
- [ ] `{% render_calendar calendar %}` outputs a functional monthly grid
- [ ] `{% render_calendar calendar mode="yearly" %}` outputs yearly grid
- [ ] Tag available after `{% load cal_tags %}`
- [ ] HTMX navigation works when URL routes are mounted
- [ ] `mini/monthly_grid.html` renders without error; shows event indicators
- [ ] Tests: `detail_event_view` (200, 404 wrong site), `event_item` permission
      branching, `render_calendar` tag output, `can_edit` in view context
