# Spec: DjangoCMS Integration

**Host project:** `saint_laurent_s3` (DjangoCMS 4 + djangocms-versioning)

## What Works

### Installation

`calendrier` is in `INSTALLED_APPS`. The URL namespace is mounted:

```python
path("calendrier/", include("calendrier.urls", namespace="calendrier")),
```

Required extras in `INSTALLED_APPS`:
```python
"django_cotton",          # component template loader
"crispy_bootstrap4",      # crispy-forms pack
"recurrence",
"calendrier",
```

`django_cotton.cotton_loader.Loader` must be added to the template loaders list.
The `COTTON_DIR = "components"` setting points cotton at the right folder.

Context processor added: `calendrier.context_processors.calendrier`.

### `CalendarPlugin`

Fields: `calendar` (FK), `default_view` (choice), `css_class`.

Site isolation enforced at three layers:
1. `get_form()` filters the calendar queryset to `request.site`
2. `CalendarPluginModel.clean()` rejects cross-site assignments
3. `calendar_permission_required` permission decorator at render time

### Rendering

`CalendarPlugin.render()` calls `get_monthly_context(instance.calendar)` and injects
the result into the CMS page context. The template `cms_monthly_calendar.html` is:

```html
{% load static %}
<link rel="stylesheet" href="{% static 'calendrier/calendrier.css' %}">
<script src="{% static 'calendrier/calendrier.js' %}" defer></script>
{% include "components/monthly_grid.html" %}
```

HTMX navigation works: prev/next and mode toggles point to the standalone
`/calendrier/<slug>/` URLs, which return the partial grid fragment when called
with `HX-Request: true`.

### E2E Tests (in `saint_laurent_s3`)

- `test_calendrier_assets_loaded` — JS and CSS served and attached to DOM
- `test_mode_toggle_dropdown` — dropdown opens/closes via vanilla JS
- `test_calendar_cms_plugin` — published CMS page renders monthly grid

Test fixtures:
- `e2e_calendar`: Calendar on Django Site id=1
- `cms_calendar_page`: CMS page with `CalendarPlugin`, published via djangocms-versioning
- `cms_site_pages`: required apphook pages for URL namespace resolution

## Known Issues

### `default_view` field is ignored at render time

`CalendarPlugin.render()` always calls `get_monthly_context()` regardless of the value
in `instance.default_view`. The `default_view` field is wasted UI.

**Fix:** Map `default_view` to the corresponding `get_*_context` function and template:

```python
_CONTEXT_FN = {
    "monthly": get_monthly_context,
    "weekly": get_weekly_context,
    "daily": get_daily_context,
    "yearly": get_yearly_context,
}
_TEMPLATE = {
    "monthly": "calendrier/cms_monthly_calendar.html",
    # add cms_weekly_calendar.html, etc.
}

def render(self, context, instance, placeholder):
    fn = _CONTEXT_FN[instance.default_view]
    ctx = fn(instance.calendar)
    ...
    self.render_template = _TEMPLATE[instance.default_view]
```

New CMS templates for weekly/daily/yearly views need to be created.

### Static assets inlined per-plugin render

`cms_monthly_calendar.html` emits a `<link>` and `<script>` tag on every render.
If two `CalendarPlugin` instances appear on the same CMS page, the assets will
be included twice.

**Fix:** Use the CMS `Media` class approach or move asset tags to the outer base
template via `{% addtoblock "css" %}` / `{% addtoblock "js" %}` (djangoCMS sekizai
blocks), which de-duplicate automatically.

Alternatively: add a `media` property on `CalendarPlugin`:
```python
@property
def media(self):
    return forms.Media(
        css={"all": ["calendrier/calendrier.css"]},
        js=["calendrier/calendrier.js"],
    )
```

## Acceptance Criteria for "CMS integration complete"

- [ ] Editor can add a `CalendarPlugin` to any CMS page placeholder
- [ ] `default_view` choice renders the correct initial view (monthly/weekly/daily/yearly)
- [ ] HTMX prev/next/mode toggle all work within the CMS page
- [ ] Assets not duplicated when multiple plugins are on the same page
- [ ] Site isolation verified: editing the plugin only shows calendars from the same site
- [ ] E2E tests pass for all four view modes

## Verification Steps

```bash
# In saint_laurent_s3
docker compose -f local.yml run --rm django pytest tests/e2e/test_calendar_js.py -v
```

Manual check:
1. Log in to CMS admin, create a page with a `CalendarPlugin`
2. Set `default_view` to "weekly" — verify weekly grid renders, not monthly
3. Add a second `CalendarPlugin` on the same page — verify CSS/JS not duplicated in HTML source
