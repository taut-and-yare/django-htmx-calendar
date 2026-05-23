# Template Customization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Drop django-cotton, restructure templates into `components/full/` and `components/mini/` variant directories, add CSS custom properties + `data-cal-*` hooks, wire CMS plugin `default_view` and `variant`, add `CalendarChooserBlock.get_context`, and implement `{% render_calendar %}` tag.

**Architecture:** Path-based `{% include %}` replaces all `<c-...>` cotton tags. A `cal_variant` context variable selects the component subdirectory. Precompiled Tailwind CSS ships as a static file; assets are the host project's responsibility.

**Tech Stack:** Django templates, Tailwind CSS v4, vanilla JS, django-cms, Wagtail.

**Spec:** `docs/superpowers/specs/2026-05-23-template-customization-design.md`

---

## File Map

### Created
```
calendrier/templates/calendrier/components/full/
  header_section.html       monthly_grid.html        weekly_grid.html
  calendar_label.html       monthly_table_header.html weekly_table_header.html
  prev.html                 monthly_day.html          daily_grid.html
  next.html                 event_item.html           yearly_grid.html
  mode_toggle.html          event_tooltip.html        yearly_month.html
                            day_events.html

calendrier/templates/calendrier/components/mini/
  monthly_grid.html  monthly_day.html  event_item.html  event_tooltip.html

calendrier/templates/calendrier/
  cms_weekly_calendar.html  cms_daily_calendar.html  cms_yearly_calendar.html

calendrier/migrations/00XX_calendarplugincmodel_add_variant.py
tailwind.config.js   (dev only, not in wheel)
```

### Modified
```
calendrier/context_processors.py     — add cal_variant
calendrier/templates/calendrier/base.html            — remove asset tags
calendrier/templates/calendrier/monthly_calendar.html
calendrier/templates/calendrier/weekly_calendar.html
calendrier/templates/calendrier/daily_calendar.html
calendrier/templates/calendrier/yearly_calendar.html
calendrier/templates/calendrier/cms_monthly_calendar.html — pure fragment
calendrier/static/calendrier/calendrier.css          — full custom property set
calendrier/static/calendrier/calendrier.js           — tooltip listener
calendrier/views.py                                  — get_template_for_mode path
calendrier/cms_plugins.py                            — variant + default_view
calendrier/wagtail_blocks.py                         — get_context + variant
calendrier/templatetags/cal_tags.py                  — render_calendar tag
calendrier/tests/test_views.py                       — template name assertions
calendrier/tests/test_cms_plugins.py                 — variant + default_view tests
README.md   CHANGELOG.md
```

### Deleted
```
calendrier/templates/components/   (entire directory — flat cotton versions)
```

---

## Task 1: Context processor + base.html foundation

**Files:** `calendrier/context_processors.py`, `calendrier/templates/calendrier/base.html`

- [ ] Add `cal_variant` to `calendrier_context()`: `getattr(settings, "CALENDRIER_VARIANT", "full")`
- [ ] Slim `base.html` to block wiring only — remove `{% load static %}`, `{% block extra_head %}`, and asset tags. Keep `calendrier_dialog_content` and `calendrier_content` blocks.
- [ ] Write test: `calendrier_context()` returns `cal_variant="full"` by default, and `"mini"` when `CALENDRIER_VARIANT="mini"` in settings (`override_settings`).
- [ ] Run `pytest calendrier/tests/test_context_processors.py` — pass.
- [ ] Commit: `refactor: add cal_variant to context processor, strip assets from base.html`

---

## Task 2: Shared components → `components/full/`

**Files:** 5 new files under `calendrier/templates/calendrier/components/full/`

Convert the 5 shared cotton components to plain Django templates — no structural changes, just rename and move:

- [ ] Copy `components/header_section.html` → `calendrier/components/full/header_section.html`. Replace the 4 `<c-...>` calls with `{% include "calendrier/components/full/calendar_label.html" %}`, `{% include ".../prev.html" %}`, `{% include ".../next.html" %}`, `{% include ".../mode_toggle.html" %}`. Add `{# Context: calendar, view_mode, cal_variant, ... #}` comment.
- [ ] Copy `calendar_label.html`, `prev.html`, `next.html`, `mode_toggle.html` → `full/`. No functional changes — these templates have no cotton inside them. Add context comments.
- [ ] No new tests needed (covered by view tests once grids are wired).
- [ ] Commit: `refactor: move shared components to components/full/, drop cotton`

---

## Task 3: Monthly grid → `components/full/`

**Files:** `full/monthly_grid.html`, `full/monthly_table_header.html`, `full/monthly_day.html`, `full/event_item.html`, `full/event_tooltip.html`

The key structural change: `<c-monthly-day>` had a slot for the event list. In the new design, `monthly_day.html` renders the day cell and loops over `d.events` itself, including `event_item.html` per occurrence.

- [ ] Create `full/monthly_grid.html` from `components/monthly_grid.html`:
  - Replace `<c-header-section mode=view_mode />` → `{% include "calendrier/components/full/header_section.html" %}`
  - Replace `<c-monthly-table-header />` → `{% include "calendrier/components/full/monthly_table_header.html" %}`
  - Replace the entire `<c-monthly-day>...</c-monthly-day>` block → `{% include "calendrier/components/full/monthly_day.html" with d=d %}` (the event list and "+N more" move into `monthly_day.html`)
  - Add `data-cal-grid="monthly"` and `class="calendrier-root"` + `data-cal-variant="{{ cal_variant }}"` to the root `<div>`
- [ ] Create `full/monthly_table_header.html` — copy from `components/monthly_table_header.html`, no functional changes.
- [ ] Create `full/monthly_day.html` from `components/monthly_day.html`:
  - Remove `{{ slot }}` — replace with event loop: `{% for e in d.events|slice:":2" %}{% include "calendrier/components/"|add:cal_variant|add:"/event_item.html" with event=e %}{% endfor %}`
  - Add "+N more" inline where it was in the grid
  - Add `data-cal-day`, `data-cal-today` (conditional), `data-cal-in-month` (conditional) attributes
- [ ] Create `full/event_item.html`:
  - Renders a single `<li>` with `data-cal-event`, optional `data-cal-unavail`
  - `data-cal-event-title`, `data-cal-event-time`, `data-cal-event-url` for JS tooltip access
  - Inline title+time link (moved from monthly_grid.html inner markup)
  - Ends with `{% include "calendrier/components/"|add:cal_variant|add:"/event_tooltip.html" %}`
- [ ] Create `full/event_tooltip.html` — empty for now (placeholder `{% comment %}tooltip TBD{% endcomment %}`)
- [ ] Commit: `refactor: monthly grid components to full/, introduce event_item.html`

---

## Task 4: Wire monthly page templates + update views + delete cotton

**Files:** `monthly_calendar.html`, `cms_monthly_calendar.html`, `views.py`, `test_views.py`, delete `components/`

- [ ] Update `monthly_calendar.html`: replace `<c-monthly-grid />` with `{% include "calendrier/components/"|add:cal_variant|add:"/monthly_grid.html" %}`. Move `{{ add_event_form.media }}` into an `{% block calendrier_extra_head %}` directly in this file (no longer in base.html).
- [ ] Update `cms_monthly_calendar.html`: strip asset tags, change include to `{% include "calendrier/components/"|add:cal_variant|add:"/monthly_grid.html" %}`.
- [ ] Update `views.py` `get_template_for_mode`: HTMX path changes from `f"components/{mode}_grid.html"` to `f"calendrier/components/{getattr(settings, 'CALENDRIER_VARIANT', 'full')}/{mode}_grid.html"`.
- [ ] Update `test_views.py`: assertions that check `t.name == "components/monthly_grid.html"` → `"calendrier/components/full/monthly_grid.html"`. Same for daily, weekly, yearly (update all at once, tests for other views will fail until Tasks 5-7 complete — accept this temporarily or do them together).
- [ ] Run `pytest calendrier/tests/test_views.py -k monthly` — pass.
- [ ] Delete `calendrier/templates/components/` directory (the old flat cotton files). Do NOT delete yet if weekly/daily/yearly view tests still reference old paths — coordinate with Task 7.
- [ ] Commit: `refactor: wire monthly page templates, update view template paths`

---

## Task 5: Weekly grid → `components/full/`

**Files:** `full/weekly_grid.html`, `full/weekly_table_header.html`, `weekly_calendar.html`

- [ ] Create `full/weekly_grid.html` from `components/weekly_grid.html`:
  - Replace `<c-header-section mode=view_mode />` → include
  - Replace `<c-weekly-table-header />` → include
  - Add `data-cal-grid="weekly"` to root `<div>`
  - Event items in weekly grid are inline `<a>` blocks (no separate event_item.html — the time-grid layout is fundamentally different from monthly). Leave as-is for now; add `data-cal-event` to the `<a>` elements.
- [ ] Create `full/weekly_table_header.html` — direct copy from `components/weekly_table_header.html`.
- [ ] Update `weekly_calendar.html`: replace `<c-weekly-grid />` with `{% include %}`, add form media block.
- [ ] Run `pytest calendrier/tests/test_views.py -k weekly` — pass.
- [ ] Commit: `refactor: weekly grid to full/`

---

## Task 6: Daily grid → `components/full/`

**Files:** `full/daily_grid.html`, `daily_calendar.html`

- [ ] Create `full/daily_grid.html` from `components/daily_grid.html`:
  - Replace `<c-header-section mode=view_mode />` → include
  - Add `data-cal-grid="daily"` to root `<div>`
  - Add `data-cal-event` to event `<a>` elements (time-grid layout, inline events)
- [ ] Update `daily_calendar.html`: replace `<c-daily-grid />` with `{% include %}`, add form media block.
- [ ] Run `pytest calendrier/tests/test_views.py -k daily` — pass.
- [ ] Commit: `refactor: daily grid to full/`

---

## Task 7: Yearly grid → `components/full/` + delete cotton

**Files:** `full/yearly_grid.html`, `full/yearly_month.html`, `yearly_calendar.html`

- [ ] Create `full/yearly_grid.html` from `components/yearly_grid.html`:
  - Replace `<c-header-section mode=view_mode />` → include
  - Replace `{% for month in months %}<c-yearly-month />{% endfor %}` → `{% for month in months %}{% include "calendrier/components/full/yearly_month.html" with month=month %}{% endfor %}`
  - Add `data-cal-grid="yearly"` to root `<div>`
- [ ] Create `full/yearly_month.html` from `components/yearly_month.html` — no cotton inside, direct copy. Replace hardcoded `datetime="2021-12-27"` with `{{ day.date|date:"Y-m-d" }}`.
- [ ] Update `yearly_calendar.html`: replace `<c-yearly-grid />` with `{% include %}`, add form media block.
- [ ] Run `pytest calendrier/tests/test_views.py` — all pass.
- [ ] **Now safe to delete** `calendrier/templates/components/` entirely.
- [ ] Commit: `refactor: yearly grid to full/, delete cotton component directory`

---

## Task 8: CSS architecture

**Files:** `calendrier/static/calendrier/calendrier.css`, `tailwind.config.js`, templates (data attributes)

- [ ] Create `tailwind.config.js` at repo root — content paths point to `calendrier/templates/**/*.html`. Define `accent` as a CSS variable alias (`color-accent: var(--cal-accent)`).
- [ ] Update `calendrier.css`:
  - Replace existing 5-var block with full custom property set from spec Section 3 (14 vars: brand, surface, text, event, sizing).
  - Add `.calendrier-root[data-cal-variant="mini"]` block with compact sizing vars.
  - Add component-level rules that consume the custom properties (e.g. `.calendrier-root [data-cal-header]`, `.calendrier-root [data-cal-event][data-cal-unavail]`).
- [ ] Add `data-cal-header` to `<header>` in `full/header_section.html`.
- [ ] Verify `data-cal-grid`, `data-cal-day`, `data-cal-today`, `data-cal-in-month`, `data-cal-event`, `data-cal-unavail`, `data-cal-variant` attributes are present in the right templates (monthly_grid, monthly_day, event_item).
- [ ] Rebuild CSS: `npx tailwindcss -i calendrier/static/calendrier/calendrier.css -o calendrier/static/calendrier/calendrier.css --minify` (or equivalent). Commit the compiled output.
- [ ] Commit: `feat: CSS custom properties, data-cal-* attributes, rebuild bundle`

---

## Task 9: Mini variant

**Files:** `components/mini/monthly_grid.html`, `monthly_day.html`, `event_item.html`, `event_tooltip.html`, `calendrier.js`

- [ ] Write test: with `CALENDRIER_VARIANT="mini"`, the monthly view HTMX response uses `calendrier/components/mini/monthly_grid.html`.
- [ ] Create `mini/monthly_grid.html`: compact grid, no header section, no modal. Just the 7-column date grid. Root `<div>` has `class="calendrier-root" data-cal-variant="mini"`.
- [ ] Create `mini/monthly_day.html`: single button/div per day, no event list — instead includes `mini/event_item.html` per event (renders a dot).
- [ ] Create `mini/event_item.html`: renders a `<span class="size-1.5 rounded-full bg-accent" data-cal-event ...>` dot with `data-cal-event-title`, `data-cal-event-time` attributes for the tooltip.
- [ ] Create `mini/event_tooltip.html`: a hidden `<div>` positioned via JS showing title + time. Shown on click.
- [ ] Add tooltip JS to `calendrier.js`: listen for click on `[data-cal-event]` within `[data-cal-variant="mini"]`; toggle a `data-cal-tooltip-open` attribute on the event item; CSS shows/hides the tooltip via `[data-cal-tooltip-open] [data-cal-tooltip]`.
- [ ] Run tests — pass.
- [ ] Commit: `feat: mini variant monthly grid with dot events and JS tooltip`

---

## Task 10: CMS plugin — variant field + default_view + fragment templates

**Files:** `calendrier/cms_plugins.py`, new migration, `cms_weekly_calendar.html`, `cms_daily_calendar.html`, `cms_yearly_calendar.html`, `test_cms_plugins.py`

- [ ] Add `variant = models.CharField(max_length=32, choices=[("full","Full"),("mini","Mini")], default="full")` to `CalendarPluginModel`. Add to `CalendarPluginForm.Meta.fields`.
- [ ] Generate migration: `python -m pytest --co -q` first to confirm test DB state, then `django-admin makemigrations calendrier`.
- [ ] Wire `default_view` in `CalendarPlugin.render()`: use `_CTX_FN = {"monthly": get_monthly_context, ...}` dict; set `self.render_template = f"calendrier/cms_{instance.default_view}_calendar.html"`; inject `ctx["cal_variant"] = instance.variant`.
- [ ] Create `cms_weekly_calendar.html`, `cms_daily_calendar.html`, `cms_yearly_calendar.html` — each is a 1-line pure fragment: `{% include "calendrier/components/"|add:cal_variant|add:"/{mode}_grid.html" %}`.
- [ ] Write tests:
  - `test_plugin_render_respects_default_view`: mock `render()`, assert `weekly` default_view puts weekly context in output.
  - `test_plugin_render_injects_variant`: assert `ctx["cal_variant"] == "mini"` when `instance.variant = "mini"`.
- [ ] Run `pytest calendrier/tests/test_cms_plugins.py` — pass.
- [ ] Commit: `feat: CMS plugin variant field, wire default_view, add fragment templates`

---

## Task 11: Wagtail block — get_context + variant

**Files:** `calendrier/wagtail_blocks.py`, `calendrier/templates/calendrier/blocks/calendar_chooser_block.html`, `test_wagtail.py`

- [ ] Add `get_context` to `CalendarChooserBlock`:
  ```python
  def get_context(self, value, parent_context=None):
      ctx = super().get_context(value, parent_context)
      if value:
          variant = (parent_context or {}).get("cal_variant", "full")
          ctx.update(get_monthly_context(value))
          ctx["cal_variant"] = variant
      return ctx
  ```
- [ ] Add `variant` as a `ChoiceBlock` child: `CalendarChooserBlock` becomes a `StructBlock` wrapping the chooser and a `ChoiceBlock(choices=[("full","Full"),("mini","Mini")], default="full")`.
- [ ] Create `calendrier/templates/calendrier/blocks/calendar_chooser_block.html`: `{% include "calendrier/components/"|add:cal_variant|add:"/monthly_grid.html" %}`.
- [ ] Write test: `CalendarChooserBlock().get_context(calendar_instance)` returns a dict with `days`, `cal_variant`, `calendar` keys.
- [ ] Run `pytest calendrier/tests/test_wagtail.py` — pass.
- [ ] Commit: `feat: CalendarChooserBlock get_context + variant support`

---

## Task 12: `{% render_calendar %}` template tag

**Files:** `calendrier/templatetags/cal_tags.py`, `test_context_processors.py` or new `test_cal_tags.py`

Ref: `docs/specs/04-templatetag-rendering.md`

- [ ] Implement `render_calendar` simple tag in `cal_tags.py`:
  - Signature: `render_calendar(context, calendar, mode="monthly", **kwargs)`
  - Reads `cal_variant` from context (fallback: `CALENDRIER_VARIANT` setting, fallback: `"full"`)
  - Calls the correct `get_*_context` service function for `mode`
  - Renders `f"calendrier/components/{variant}/{mode}_grid.html"` via `render_to_string`
  - Returns `mark_safe(html)`
  - Does **not** emit asset tags — docstring notes this explicitly
- [ ] Write tests:
  - `test_render_calendar_monthly`: tag output contains the calendar slug in an `id` attribute
  - `test_render_calendar_respects_mode`: `mode="yearly"` output contains yearly grid markup
  - `test_render_calendar_uses_cal_variant`: with `cal_variant="mini"` in context, tag uses mini template
- [ ] Run `pytest calendrier/tests/test_cal_tags.py` — pass.
- [ ] Commit: `feat: render_calendar template tag`

---

## Task 13: Documentation + CHANGELOG

**Files:** `README.md`, `CHANGELOG.md`

- [ ] Add "Template Customization" section to README with four sub-sections (Setup, CSS custom properties table, Overriding templates, Variants) — see spec Section 6 for full outline.
- [ ] Add "Usage: `{% render_calendar %}`" sub-section to README.
- [ ] Add CHANGELOG breaking change entry: cotton loader no longer needed, template paths moved from `components/foo.html` to `calendrier/components/full/foo.html`.
- [ ] Commit: `docs: template customization README section + CHANGELOG breaking change`

---

## GitHub Issues to create (post-plan)

Each task above maps to one or more prioritized issues:

| Priority | Task | Closes existing issue |
|---|---|---|
| P0 | Task 1–4 (monthly foundation) | #2 (cotton), #5 (assets) |
| P0 | Task 10 (CMS plugin) | #4 (default_view) |
| P1 | Task 5–7 (weekly/daily/yearly) | — |
| P1 | Task 9 (mini variant) | — |
| P1 | Task 11 (Wagtail block) | #8 (CalendarChooserBlock) |
| P1 | Task 12 (template tag) | #11 (render_calendar) |
| P2 | Task 8 (CSS architecture) | — |
| P2 | Task 13 (docs) | — |
