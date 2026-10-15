# Extension points: template sets, labels, permission policy

**Date:** 2026-10-15
**Status:** Draft, awaiting owner review
**Builds on:** `2026-10-13-clean-base-design.md` (0.4.0, merged on `main`, not published)

## 1. Purpose

The package must work out of the box, with no configuration, and still let
each site, or each calendar within a site, differ. Three concerns need that:

- **Rendering.** A site or a calendar can replace any template, and only the
  templates it changes.
- **Categories and tags.** The package knows how to colour-code events, show a
  legend and filter by label. Which labels exist, and where they are stored, is
  supplied from outside, so the package stays agnostic.
- **Permissions.** Who may view, add, edit, delete and publish is decided by a
  pluggable policy.

Two projects use the package: multi_site (renaud today, naturalistes soon,
each a site of one Django project) and saint-laurent-le-minier.fr (a Wagtail
site). Only renaud runs it in production, on 0.3.1. This spec does not keep
compatibility with 0.3.1 or 0.4.0: renaud is adapted in multi_site instead
(section 4.10).

## 2. What exists

| Concern | Exists | Missing |
|---|---|---|
| Out of the box | Default templates, a default permission rule, `CALENDRIER_BASE_TEMPLATE` | The look needs the host's Tailwind 4 with an `accent` colour. That is the styling contract, a separate spec |
| Template overrides | Shadowing a template path, project-wide | Anything per site or per calendar |
| Categories | `EventCategory` (calendar-scoped: name, slug) attached per calendar membership; each `Occurrence` carries its membership's categories | Colour, order, admin, form field, rendering, filtering, tags, any way to plug in another source |
| Permissions | `CALENDRIER_PERMISSION_CHECK`, a function `(user, calendar, action) -> bool`; actions view, add, edit, delete, publish, approve; `{% calendar_can %}` | `view` is never checked, so a private calendar is impossible. The function never sees the event. Which statuses a user sees is hard-coded: grids show published events only, to everyone |

## 3. Decisions

| # | Decision | Reason |
|---|---|---|
| 1 | One extension point per concern, each with a default that works with no configuration | Out of the box and overridable at once |
| 2 | Per-calendar choices resolve through one chain: embed, then the calendar's field, then a code rule, then a settings default, then the package default | One rule everywhere. A plain Django project can stay code-only by leaving the fields blank |
| 3 | An editor's choice on a calendar beats a code rule | Code already controls which options exist, so editors can only pick registered ones |
| 4 | Per-calendar choices are fields on the core `Calendar` model; their menus are built from settings | Editable in Wagtail and the Django admin with no second model. Adding an option needs no migration |
| 5 | Templates are overridden through named template sets that fall back to the package's templates | A site overrides only what it changes, per calendar |
| 6 | Labels come from providers behind a small interface; the built-in provider uses `EventCategory` | Agnostic package, working default |
| 7 | No taggit provider ships with the package | It would make `Event` depend on taggit. A site's tags live in its own app |
| 8 | Permissions go through a policy class; every read view checks `view` | Private calendars, rules that see the event, visibility in one place |
| 9 | Users who may edit see unpublished events in grids, marked by status | Today a pending event appears nowhere on the site |
| 10 | Every `calendrier` leftover is renamed; settings take the prefix `CALENDAR_` | One naming break, while only renaud depends on the package |
| 11 | No compatibility layer for 0.3.1 or 0.4.0 | Only renaud uses the package; it is adapted in multi_site |

## 4. Design

### 4.1 The configuration chain

Four per-calendar options exist:

| Option | Meaning | Package default |
|---|---|---|
| `template_set` | Name of a registered template set, or empty for the package templates | empty |
| `label_providers` | Ordered list of registered provider names | `["categories"]` |
| `views` | Subset of `monthly`, `weekly`, `daily`, `yearly` | all four |
| `default_view` | One of `views` | `monthly` |

`htmx_calendar.options.calendar_options(calendar, embed=None)` returns a frozen
`CalendarOptions` dataclass with those four attributes. For each option it takes
the first value found in:

1. `embed`: a dict of options passed by an embed (`{% render_calendar %}`, a
   Wagtail block or page, or the `set` query parameter of an HTMX request).
2. The calendar's own field, when not blank.
3. `CALENDAR_RULES`: an optional dotted path to a function
   `(calendar) -> dict`, returning any subset of the options.
4. `CALENDAR_DEFAULTS`: a dict in settings, any subset of the options.
5. The package default.

A value that names something not registered (a set or provider removed from
settings) is skipped with a logged warning, and the next layer is used.
`default_view` not in `views` falls back to the first of `views`.

### 4.2 Template sets

**Short names.** Every package template gets a short name, its file name
without extension: `monthly_day`, `header_section`, `event_detail`,
`modal_form`, `monthly_calendar`, `base`, and so on. Components keep their
0.4.0 path `htmx_calendar/components/<name>.html`; the other templates keep
`htmx_calendar/<name>.html`. No two short names collide.

**A set** is a directory `htmx_calendar/sets/<set>/` in any template directory,
holding `<name>.html` files for the templates it replaces, and nothing else.
`htmx_calendar.templating.template_names(name, template_set)` returns
`["htmx_calendar/sets/<set>/<name>.html", "<package path of name>"]`, or only
the package path when the set is empty.

**In templates**, every include of a package template becomes
`{% cal_include "<name>" %}`, with optional keyword arguments added to the
context: `{% cal_include "form_field" field=form.title %}`. The tag reads the
set from the context variable `cal_options` (a `CalendarOptions`), loads the
first existing name with `select_template`, and renders it with the current
context, as `{% include %}` does. The chosen template is memoised per name in
the render context, because the monthly grid includes the day cell 42 times.

**In views**, every `render()` call passes `template_names(...)` for the page,
the HTMX fragment, the event summary and the form, so a set can replace a
whole grid as well as its parts. Page templates extend `cal_base`, a context
variable holding the resolved `base` template.

**Extending instead of copying.** The package templates gain named blocks at
the points a site is likely to change (the cell body, the event line, the
header's left and right parts, the form footer). A set file can
`{% extends "htmx_calendar/components/monthly_day.html" %}` and replace one
block.

**Registration.** `CALENDAR_TEMPLATE_SETS` maps set names to the labels shown
in the editors' menu, e.g. `{"renaud": "Renaud"}`. The package registers its
own sets the same way; this spec ships none (the compact set belongs to the
rendering spec).

**HTMX navigation keeps the set.** Every URL a grid emits for navigation
(previous, next, today, the view switcher, a day link) carries `set=<name>`
when the set came from an embed. A request's `set` parameter is accepted only
if it is registered; otherwise it is ignored.

**`{% render_calendar %}`**, minimal, is the embed in plain templates:

```django
{% load cal_tags %}
{% render_calendar calendar view="monthly" set="compact" %}
```

It needs `request` in the context, checks `view` (section 4.4), builds the
context the corresponding view builds, and renders the grid fragment inline.
Arguments are optional and feed the `embed` layer of the chain.

### 4.3 Labels

**The value.**

```python
@dataclass(frozen=True)
class Label:
    key: str            # unique within a calendar, e.g. "category:concert"
    name: str
    colour: str | None  # "#rrggbb"
    group: str          # legend heading, e.g. "Catégorie"
```

**The provider interface.**

```python
class LabelProvider:
    name: str                       # registry key
    verbose_name: str               # shown in the editors' menu

    def labels(self, calendar) -> list[Label]: ...
    def labels_for_events(self, calendar, event_ids) -> dict[int, list[Label]]: ...
    def filter_events(self, calendar, events, keys) -> QuerySet: ...

    # Optional, for editing labels in the event form.
    def form_field(self, calendar) -> forms.Field | None: return None
    def initial(self, calendar, event): return None
    def save(self, calendar, event, value) -> None: ...
```

`labels_for_events` must answer in a bounded number of queries, independent of
the number of events. `filter_events` narrows a queryset of `Event` to those
carrying any of `keys` that belong to this provider.

**Registration.** `CALENDAR_LABEL_PROVIDERS` maps names to dotted class paths.
The package registers `"categories"`.

**Services.** `occurrences_for_calendar_between` gains an optional
`label_keys` argument. When given, each provider filters the calendar's events
before recurrences are expanded. Each `Occurrence` gains `labels`, a tuple of
`Label`, filled by one `labels_for_events` call per provider per render. Its
existing `categories` attribute is removed.

**Filtering semantics.** Selected keys are grouped by `Label.group`. Within a
group the keys combine with OR; across groups, with AND.

**Filtering happens on the server, through HTMX.** The month cell's
"first two events plus +N more" and the week and day views' overlap lanes are
computed on the server, so events must be filtered before that layout, not
hidden in the browser afterwards. A filter change is one request for the grid
being shown; label controls use `hx-sync` so that only the last of several
quick changes applies. The selected labels travel in the grid's own URLs and
are not pushed to the address bar, which belongs to the host page when the
calendar is embedded. Client-side highlighting (e.g. on hovering a legend
entry) needs no package support: events already carry `data-cal-labels`.

**Rendering.** All templates below are overridable through sets.

- Each event element gets `data-cal-labels="<space-separated keys>"` and, when
  any of its labels has a colour, `style="--cal-event-colour: <colour>"` from
  the first coloured label in provider order. The package stylesheet uses the
  variable for the event's marker.
- `label_filter` (new template) renders the legend and filter controls above
  the grid, only when the calendar's providers return at least one label.
  Choosing labels re-fetches the grid through HTMX with `label=<key>`
  repeated; navigation URLs carry the selected labels as they carry the set.
- `event_detail` lists the event's labels.
- When a provider returns a `form_field`, the event form shows it as field
  `labels_<provider name>`, and saving calls the provider's `save`.

**The built-in provider `categories`** wraps `EventCategory`:

- `EventCategory` gains `colour` (optional, validated `#rrggbb`) and `order`
  (integer, default 0); categories sort by `order`, then name.
- Keys are `category:<slug>`; the group is the translated string "Category".
- Editing is a multiple choice of the calendar's categories, saved as the
  membership's categories.
- `EventCategory` is registered in the Django admin, and in Wagtail as a
  snippet whose listing is filtered to calendars of the current site.

**Tags** are not shipped. The docs carry a worked example of a provider over a
host app's own tag model.

### 4.4 Permission policy

**The class.**

```python
class CalendarPolicy:
    def can(self, user, action, calendar, event=None) -> bool: ...
    def visible_statuses(self, user, calendar) -> set[str]: ...
```

Actions keep their constants in `htmx_calendar.permissions`: view, add_event,
edit_event, delete_event, publish_event, approve_event. `CALENDAR_POLICY` is a
dotted path to the class; the package instantiates it once.

**Built-in policies.**

| Policy | view | add, edit, delete, publish, approve | visible_statuses |
|---|---|---|---|
| `DefaultPolicy` (the default) | everyone | active staff | published; every status for users who may edit |
| `ModelPermissionsPolicy` | everyone | Django permissions `add_event`, `change_event`, `delete_event`, `publish_event` (publish and approve both use `publish_event`) | published; every status for users with `change_event` |

`ModelPermissionsPolicy` lets a Wagtail site grant calendar rights in Wagtail's
group permissions screen. `publish_event` is a new custom permission on
`Event`.

**Authors.** `Event` gains `created_by` (nullable foreign key to the user
model, `SET_NULL`), set by the add view. It makes rules such as "authors may
edit their own events" expressible in a host's policy.

**Enforcement points.**

- The four grid views, their HTMX fragments and the event summary check
  `view`. Refused: an anonymous user is redirected to the login page, an
  authenticated user gets 403.
- The add, edit, delete and publish paths check their action, passing the
  event where there is one.
- `{% render_calendar %}` renders nothing when `view` is refused.
- `{% calendar_can calendar "edit_event" event=e as can_edit %}`: the tag gains
  an optional `event`.
- Grid and summary queries take their statuses from `visible_statuses`. Event
  elements that are not published carry `data-cal-status="<status>"`.

`CALENDRIER_PERMISSION_CHECK` and `check_permission` are removed;
`htmx_calendar.permissions.can(user, action, calendar, event=None)`, which
delegates to the configured policy, is the single entry point the package's
views and tags call.

### 4.5 Views offered

- The view switcher lists only `views`, and is not rendered when `views` has
  one entry.
- The URL of a view not in `views` answers 404.
- A new URL `<calendar_slug>/` redirects to `default_view`.

### 4.6 Renames

| 0.4.0 | New |
|---|---|
| `CALENDRIER_BASE_TEMPLATE` | `CALENDAR_BASE_TEMPLATE` |
| `CALENDRIER_PERMISSION_CHECK` | removed; `CALENDAR_POLICY` |
| `htmx_calendar.context_processors.calendrier` | `htmx_calendar.context_processors.calendar` |
| context variable `calendrier_base_template` | `calendar_base_template` |
| template blocks `calendrier_content`, `calendrier_extra_head`, `calendrier_dialog_content` | `calendar_content`, `calendar_extra_head`, `calendar_dialog_content` |
| `.calendrier-root` and its variables in `htmx_calendar.css` | removed (no template applies them) |
| `htmx_calendar.conf` constants | renamed to the new setting names |
| docstrings naming "calendrier" | "htmx_calendar" |

Migration files keep their names and history.

### 4.7 Settings

| Setting | Type | Default |
|---|---|---|
| `CALENDAR_BASE_TEMPLATE` | template name | `"base.html"` |
| `CALENDAR_POLICY` | dotted path | `"htmx_calendar.policy.DefaultPolicy"` |
| `CALENDAR_TEMPLATE_SETS` | dict name → label | `{}` |
| `CALENDAR_LABEL_PROVIDERS` | dict name → dotted path | `{}` (the package's `categories` is always registered) |
| `CALENDAR_DEFAULTS` | dict of options (section 4.1) | `{}` |
| `CALENDAR_RULES` | dotted path to `(calendar) -> dict` | `None` |

### 4.8 Data model

One migration:

- `Calendar.template_set` (char, blank), `Calendar.label_providers` (JSON list,
  blank), `Calendar.views` (JSON list, blank), `Calendar.default_view` (char,
  blank). Blank means "not set here": the chain continues.
- `EventCategory.colour` (char 7, blank), `EventCategory.order` (integer,
  default 0).
- `Event.created_by`.
- `Event` permission `publish_event`.

### 4.9 Editing surfaces and startup checks

- **Wagtail:** the `Calendar` snippet shows the four fields; `template_set`
  and `label_providers` offer menus built from the registries; `views` is a
  set of checkboxes. `EventCategory` is a snippet as described in 4.3.
- **Django admin:** the same fields on `CalendarAdmin`, with the same menus;
  `EventCategory` registered.
- **Startup checks:** `CALENDAR_POLICY`, `CALENDAR_RULES` and every provider
  path must import; names in `CALENDAR_DEFAULTS` must be registered; option
  values must be valid. Each failure is a system check error.

### 4.10 Work in multi_site (outside this repository)

Recorded so the cost is visible; done in multi_site when it upgrades:

- Rename settings, the context processor and the template blocks.
- Replace `calendrier_permission_check` with a policy class (its per-site
  editors-group logic moves into `can`).
- Move renaud's four overrides into `templates/htmx_calendar/sets/renaud/`,
  register the set, and either set it on renaud's calendar or map renaud's
  site to it in `CALENDAR_RULES`.
- Set renaud's calendar to offer month and day only; its header override may
  then become unnecessary.

## 5. Tests

- **Chain:** each layer beats the ones below it; a blank field defers;
  unregistered names fall back with a warning; `default_view` outside `views`
  falls back.
- **Template sets:** a test set (under `tests/templates/`) overriding one
  component applies to a calendar that names it and to no other; a set file
  extending a package block works; fragment and page responses use the set's
  templates; navigation URLs carry `set`; an unregistered `set` parameter is
  ignored; the day cell's template is resolved once per render.
- **Labels:** a fake provider defined in the tests proves the package depends
  only on the interface; the built-in provider's query count stays constant
  as events grow; OR within a group and AND across groups; colour variable and
  data attributes on events; no legend without labels; editing labels in the
  form saves through the provider; the category snippet listing is
  site-filtered.
- **Policy:** every read endpoint refuses `view` (login redirect for
  anonymous, 403 otherwise); the event reaches `can` on edit, delete and
  publish; `visible_statuses` changes what grids and the summary show;
  `ModelPermissionsPolicy` follows Django permissions; `created_by` is set on
  create.
- **Views offered:** the switcher lists only offered views; others answer
  404; the calendar root redirects to the default view.
- **Renames:** no `calendrier` string remains outside migrations.
- **`{% render_calendar %}`:** renders the requested view and set inline;
  renders nothing without `view`.
- All of it on the six tox environments of 0.4.0.

## 6. Out of scope

- **Rendering spec:** the styling contract (what makes the look work out of
  the box), the compact set's design, the phone layout.
- **Host API spec:** upcoming events, creating events in code, rich-text
  descriptions.
- **Wagtail spec:** a block and a page that render a calendar (both feed the
  embed layer of section 4.1), and site scoping of the `Calendar` chooser.
- Occurrence overrides (cancel or move one occurrence) in the UI.

## 7. Risks

| Risk | Handling |
|---|---|
| `{% cal_include %}` costs a template lookup per include | Memoised per render (4.2); covered by a test |
| Wagtail snippet forms with menus built at runtime | A custom form or panel supplies the choices; covered by a test on the snippet's edit form |
| Editors now see drafts and pending events in grids | Marked by `data-cal-status`; flagged in the CHANGELOG |
| Anyone can request a calendar with another registered set via `?set=` | Sets are presentation only; only registered names are accepted |
| `CALENDAR_` could collide with another app's settings | Low; the names are specific (`CALENDAR_POLICY`, …) |

## 8. Implementation order

One spec, three plans, each releasable on its own:

1. Renames, the configuration chain, the policy and views offered.
2. Template sets, `{% cal_include %}`, `{% render_calendar %}`.
3. Labels: the provider interface, the built-in provider, rendering and
   filtering.

## 9. Acceptance criteria

- [ ] With no `CALENDAR_*` setting, a calendar renders, navigates and accepts
      events from staff exactly as in 0.4.0, except that staff see
      unpublished events marked in grids.
- [ ] A calendar's template set can come from an embed, an editor's choice
      (Wagtail snippet or Django admin), `CALENDAR_RULES` or
      `CALENDAR_DEFAULTS`, in that order of precedence.
- [ ] A set overrides one template without copying the others.
- [ ] A calendar can show colour-coded, filterable labels from the built-in
      provider and from a provider defined outside the package.
- [ ] A calendar can be made private, and a policy can decide per event.
- [ ] A calendar can offer a subset of views.
- [ ] No `calendrier` name remains outside migrations.
- [ ] All six tox environments pass.
