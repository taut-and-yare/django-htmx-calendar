# Spec: Wagtail Integration

**Host project:** `multi_site` (Django 6 + Wagtail 7, multi-tenant)

## Current State

### Installation

`calendrier` is in `INSTALLED_APPS` (the standalone package, installed via `pip install -e`).
URLs mounted at:

```python
path("calendrier/", include(("calendrier.urls", "calendrier"))),
```

Permission check wired:
```python
CALENDRIER_PERMISSION_CHECK = "multi_site.apps.core.auth.calendrier_permission_check"
```

`django_cotton` is in INSTALLED_APPS with its template loader. The context processor
is registered.

### `StagesCalendar` — Hardcoded PoC Page

`multi_site/sites/renaud/models.py` defines:

```python
class StagesCalendar(Page):
    template = "renaud/stages_calendar.html"
    CALENDAR_SLUG = "stages"

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        try:
            calendar = Calendar.objects.get(slug=self.CALENDAR_SLUG, site=request.site)
            context["calendar"] = calendar
            context["add_event_form"] = AddEventForm(calendar=calendar)
        except Calendar.DoesNotExist:
            pass
        return context
```

Template `stages_calendar.html` uses HTMX lazy-load:

```html
<div id="calendar-grid"
     hx-get="{% url 'calendrier:monthly' calendar_slug='stages' %}"
     hx-trigger="load"
     hx-target="#calendar-grid"
     hx-swap="outerHTML">
  <div class="p-6">Loading calendar…</div>
</div>
```

This approach works: the initial page load shows a placeholder; HTMX then fetches
the monthly grid from the standalone calendrier view and swaps it in.

### `StagesIndex` — Embedded Calendar

`StagesIndex.get_context()` also embeds the calendar (same hardcoded `CALENDAR_SLUG = "stages"`):

```python
calendar = Calendar.objects.get(slug=self.CALENDAR_SLUG, site=request.site)
context["calendar"] = calendar
context["add_event_form"] = AddEventForm(calendar=calendar)
```

The `stages_index.html` template uses a similar HTMX lazy-load div plus the modal.

### Custom `monthly_grid.html` Override

`multi_site/sites/renaud/templates/components/monthly_grid.html` overrides the
package template. It's a near-duplicate of the package's template, with one
addition: links on events open the edit modal via HTMX. This is intentional for
now (site-specific event click behaviour), but creates a maintenance burden when
the package template evolves.

### E2E Tests (in `multi_site`)

Three test files cover the Wagtail integration:
- `test_calendar_navigation.py` — mode toggle, prev/next for all four views, Today button
- `test_calendar_form.py` — add-event modal, recurrence widget init, modal reset
- `test_calendar_edit.py` — edit modal opens with correct data, saves, closes

All tests use `e2e_calendar` fixture (Django Site id=1, not Wagtail Site).

## Known Issues

### 1. Hardcoded `CALENDAR_SLUG` — no editor control

Both `StagesCalendar` and `StagesIndex` use `CALENDAR_SLUG = "stages"`. This means:
- The "stages" calendar must exist with that exact slug in the DB
- Editors cannot change which calendar the page displays
- The page is tied to a single site-specific use case

**Fix:** Replace the constant with a proper `ForeignKey` to `Calendar`:

```python
class StagesCalendar(Page):
    calendar = models.ForeignKey(
        "calendrier.Calendar",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    content_panels = [
        *Page.content_panels,
        FieldPanel("calendar"),
    ]

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        if self.calendar:
            context["calendar"] = self.calendar
            context["add_event_form"] = AddEventForm(calendar=self.calendar)
        return context
```

**Migration required.** This also means the template needs to pass `calendar.slug`
instead of the hardcoded string to the `hx-get` URL.

### 2. No generic `CalendarPage` — editor cannot create one from scratch

There is no `CalendarPage` type that editors can create via "Add a page" → pick type.
The `StagesCalendar` is a site-specific workaround.

**Spec for `CalendarPage`:**

```python
class CalendarPage(Page):
    """A standalone calendar page backed by a calendrier.Calendar."""
    calendar = models.ForeignKey("calendrier.Calendar", ...)
    default_view = models.CharField(choices=..., default="monthly")
    
    content_panels = [
        *Page.content_panels,
        FieldPanel("calendar"),
        FieldPanel("default_view"),
    ]

    def get_context(self, request, *args, **kwargs):
        ctx = super().get_context(request, *args, **kwargs)
        get_fn = _VIEW_CTX_MAP[self.default_view]
        ctx.update(get_fn(self.calendar))
        return ctx
    
    def serve(self, request, *args, **kwargs):
        # Optionally: serve the calendar directly without Wagtail's page routing
        ...
```

This would live in `calendrier/wagtail_pages.py` and be importable by host projects.

### 3. `CalendarChooserBlock` defined but unused

`calendrier/wagtail_blocks.py` defines `CalendarChooserBlock` (a `SnippetChooserBlock`
wrapping `Calendar`), but it's not used in any StreamField in either host project.

**To wire it up in `multi_site`:**

```python
# renaud/models.py
from calendrier.wagtail_blocks import CalendarChooserBlock

class DefaultPage(Page):
    body = StreamField([
        ...
        ("calendar", CalendarChooserBlock(label="Calendar")),
    ], ...)
```

The block's `get_context` (not yet defined in the block) would need to call
`get_monthly_context(value)` and render `components/monthly_grid.html`.

### 4. Stale import in `test_calendar_edit.py`

```python
# Wrong — this module path does not exist:
from multi_site.apps.calendrier.models import Event
from multi_site.apps.calendrier.models import EventInCalendar

# Correct:
from calendrier.models import Event
from calendrier.models import EventInCalendar
```

The tests currently pass because `calendrier` is in `sys.path` and Python resolves
the dotted path via the installed package. But the import looks like an internal
app path and will break if the project structure changes.

### 5. `CalendarSnippetViewSet` site scoping unverified

`wagtail_hooks.py` registers `Calendar` as a snippet with:

```python
def get_queryset(self, request):
    return Calendar.objects.filter(site=request.site)
```

In Wagtail, `request.site` is a **Wagtail `Site`** object, but `Calendar.site` is
a **Django `Site`** (`django.contrib.sites.models.Site`). These are different objects.

**Risk:** The queryset filter may raise a type mismatch or silently show wrong results.

**Fix:** Scope by Django Site ID, not the Wagtail Site object:

```python
def get_queryset(self, request):
    from django.contrib.sites.models import Site as DjangoSite
    try:
        django_site = DjangoSite.objects.get(domain=request.get_host())
    except DjangoSite.DoesNotExist:
        return Calendar.objects.none()
    return Calendar.objects.filter(site=django_site)
```

Or simpler if `CurrentSiteMiddleware` populates `request.site` as a Django Site:

```python
def get_queryset(self, request):
    # request.site is Django Site (from CurrentSiteMiddleware)
    return Calendar.objects.filter(site=request.site)
```

## Remaining Tasks to Make Wagtail PoC Demonstrable

These are the minimum steps to show "a calendar on a Wagtail page, editor-configurable":

1. Fix `StagesCalendar` to use a `ForeignKey` to `Calendar` instead of hardcoded slug
2. Create a migration for the above
3. Fix the stale import in `test_calendar_edit.py`
4. Verify that the Wagtail snippet admin shows only the correct site's calendars

## Acceptance Criteria

- [ ] Editor can create a `StagesCalendar` page and pick a calendar from a site-scoped dropdown
- [ ] Page renders the selected calendar's monthly view via HTMX lazy-load
- [ ] HTMX prev/next/mode toggle all work
- [ ] Snippet admin shows only calendars for the editor's current site
- [ ] No stale imports; `pytest` passes on the Wagtail E2E suite
- [ ] `CalendarChooserBlock` renders a calendar inside a StreamField

## Verification Steps

```bash
# In multi_site
docker compose -f docker-compose.local.yml run --rm django pytest tests/e2e/ -m e2e -v
docker compose -f docker-compose.local.yml run --rm django pytest tests/e2e/test_calendar_edit.py -v
```

Manual check:
1. Open Wagtail admin, go to Snippets → Calendar
2. Verify the list is scoped to the current site
3. Create a `StagesCalendar` page, select a calendar from the dropdown
4. Visit the page — calendar should load with HTMX lazy-load
