# Spec: Template Tag Rendering

## Background

Both DjangoCMS and Wagtail use the standalone `/calendrier/` URL routes for HTMX
navigation. This works but means the calendar URL must be mounted in every host project
(`include("calendrier.urls", namespace="calendrier")`).

An alternative (or complement) is a **template tag** that renders a calendar grid
inline, without requiring the URL routes to be mounted. This is useful for:

- Simple embeds in legacy templates (no HTMX navigation needed)
- Wagtail StreamField block rendering
- Pages where adding extra URL patterns is inconvenient

## Current State

`calendrier/templatetags/cal_tags.py` contains only:

```python
@register.simple_tag(name="range")
def range_tag(start, end=None): ...
```

No calendar-rendering tag exists. There's no `{% render_calendar %}` or equivalent
in either host project.

## Proposed Implementation

### Tag Signature

```django
{% render_calendar calendar [mode="monthly"] [year=Y] [month=M] [css_class=""] %}
```

- `calendar`: a `Calendar` model instance
- `mode`: one of `monthly` (default), `weekly`, `daily`, `yearly`
- Optional date parameters
- Returns HTML string (marks it safe)

### Implementation Sketch

```python
from django import template
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from calendrier.services import (
    get_monthly_context, get_weekly_context,
    get_daily_context, get_yearly_context,
)

register = template.Library()

_CTX_FN = {
    "monthly": get_monthly_context,
    "weekly": get_weekly_context,
    "daily": get_daily_context,
    "yearly": get_yearly_context,
}

_TEMPLATE = {
    "monthly": "components/monthly_grid.html",
    "weekly": "components/weekly_grid.html",
    "daily": "components/daily_grid.html",
    "yearly": "components/yearly_grid.html",
}

@register.simple_tag(takes_context=True)
def render_calendar(context, calendar, mode="monthly", **kwargs):
    ctx = _CTX_FN[mode](calendar, **kwargs)
    html = render_to_string(_TEMPLATE[mode], ctx, request=context.get("request"))
    return mark_safe(html)
```

### HTMX Navigation Limitation

When rendered via template tag, the HTMX prev/next/mode buttons in the grid still
target `/calendrier/<slug>/` URLs. For navigation to work, the host project still
needs the URL routes mounted.

If standalone rendering is desired (no URL routes), the HTMX URLs need to either:
a. Be configurable (e.g. a `hx_endpoint` context variable), or
b. Omit navigation controls entirely in "static" mode (a `navigation=False` parameter)

### Alternative: Static (no-HTMX) render

A `{% render_calendar_static %}` tag that returns a snapshot grid with no navigation.
Suitable for email templates, PDF generation, or non-HTMX pages.

## Where to Demo

The simplest integration path is in `multi_site`'s `StagesIndex` template, replacing
the current HTMX lazy-load div with a direct template tag call:

```django
{% load cal_tags %}
{% if calendar %}
  {% render_calendar calendar mode="monthly" %}
{% endif %}
```

This would prove the concept without requiring CMS or Wagtail page types.

## Acceptance Criteria

- [ ] `{% render_calendar calendar %}` outputs a functional monthly grid
- [ ] Mode parameter selects the correct view
- [ ] The tag is available after `{% load cal_tags %}`
- [ ] If HTMX navigation is present, it works when URL routes are mounted
- [ ] At least one demo integration in `saint_laurent_s3` or `multi_site`
- [ ] Unit test covering the tag output

## Open Questions

1. Should the tag emit static assets (`<link>`, `<script>`) alongside the grid HTML?
   Currently the grid templates don't include assets — assets are expected in the
   base template. The template tag would need a way to inject them or document
   that the host template is responsible.

2. Should navigation work in "tag mode" at all? Or should the tag just render a
   static snapshot useful for CMS-embedded calendars?
