# Label display: nothing, a legend, or a filter

**Date:** 2026-10-24
**Status:** Approved by the owner
**Builds on:** `2026-10-15-extension-points-design.md` (per-calendar options and labels), `2026-10-17-event-visibility-design.md` (which labels the legend lists), merged on `main`

## 1. Purpose

Today every calendar whose visible events carry labels shows, above the
grid, a legend whose checkboxes filter the grid. Filtering should not be
assumed. A calendar may have only one type of event, so there is nothing to
filter or explain; or several types that should always all be visible, where
a colour key helps but checkboxes do not.

Each calendar chooses what appears above its grid: nothing, a legend (the
colour key alone), or the legend with its filter.

Labels themselves are not affected. Whatever the choice, events keep their
colours, the summary lists their labels, and editors set them in the event
form.

## 2. Decisions

"Owner" decisions were made in conversation; "Claude" decisions are calls
the owner has not ruled on and should check. Smaller calls in section 3 and
5 are marked "Claude's call" where they appear.

| # | Decision | By | Reason |
|---|---|---|---|
| 1 | Three choices: `none`, `legend`, `filter` | Owner | One type of event needs nothing; several always-visible types need a key without checkboxes |
| 2 | Chosen per calendar | Owner | Calendars of one site differ |
| 3 | No per-page override | Owner | No real case. It would need the choice carried in `hx-vals` on every grid request, as `set` is, and a Wagtail block holding a calendar and a choice |
| 4 | It is a fifth calendar option, resolved through the existing chain (calendar field, `CALENDAR_RULES`, `CALENDAR_DEFAULTS`, package default) | Claude | Same place and same rules as `views`, `default_view`, `template_set`, `label_providers`; a project can set its own default without touching each calendar |
| 5 | Package default `none` | Owner | Filtering is not assumed; a calendar with one type gains nothing from a legend either. The owner maintains every host app, so the default changes freely |
| 6 | Outside `filter`, a request's `label=` values are ignored | Claude | An old link must not leave the grid narrowed with no visible way to undo it |
| 7 | The legend is its own component, `label_legend` | Claude | A template set can restyle the legend and the filter separately |
| 8 | The legend lists the same labels the filter lists | Claude | One rule: labels carried by at least one event the visitor can see, in any period |

## 3. Design

### 3.1 The option

- Name `label_display`; values `none`, `legend`, `filter`; package default
  `none`.
- `htmx_calendar.options`: added to `OPTION_NAMES`, `PACKAGE_DEFAULTS`,
  `CalendarOptions` and `is_valid_option` (valid: one of the three values).
  `CALENDAR_DEFAULTS` is then checked by the existing system check (E003)
  with no change there.
- `calendar_options` looks every option up in the embed first, but nothing
  puts `label_display` in the embed (decision 3); `embed_from_request` and
  `{% render_calendar %}` stay as they are, and tests cover the four other
  layers only.
- A choices function beside `view_choices`, labels (Claude's call):
  `none` "Nothing", `legend` "Legend", `filter` "Legend with filter".

### 3.2 Data model

`Calendar` gains `label_display`: char, `max_length=10`, `blank=True`, choices
from 3.1, verbose name "labels above the grid" (Claude's call). Blank means
"not set here": the chain moves on to `CALENDAR_RULES`, as for the other
options. A plain boolean would not do: it is never blank, so it would always
override the project's rules and defaults.

One migration, `0018`; existing calendars get `""`, so they follow the
package default (`none`). The legend and filter were never released and no
site uses categories yet, so this is not listed as a breaking change.

### 3.3 Editing

- Django admin: `CalendarAdmin` uses the default form, so the field appears
  with no change.
- Wagtail: `CalendarSnippetViewSet.panels` gains `FieldPanel("label_display")`
  after `label_providers`.

### 3.4 Grid context

`rendering.grid_context` reads `cal_options.label_display`:

| | `cal_label_groups` | `cal_selected_labels` | `label=` in the request |
|---|---|---|---|
| `none` | `[]` (the legend's labels are not computed) | empty | ignored |
| `legend` | as today | empty | ignored |
| `filter` | as today | as today | narrows the grid, as today |

The context builders still get the providers in every case, so events keep
their colours and labels.

### 3.5 Templates

- `header_section` replaces its last line with: when `cal_label_groups` is
  not empty, include `label_filter` if `cal_options.label_display` is
  `filter`, else `label_legend`.
- New component `components/label_legend.html`: the same groups and coloured
  chips as `label_filter` (`data-cal-label` spans, `--cal-event-colour`, group
  names as headings), with no form, checkboxes or HTMX attributes. Its root
  carries `data-cal-label-legend`; it must not carry `data-cal-label-filter`.
  The package stylesheet's `[data-cal-label]::before` swatch then applies
  unchanged.
- The four grid roots keep their `hx-include` line as it is. With `legend`,
  no element matches `[data-cal-label-filter]`, so nothing is included.
- `{% render_calendar %}` follows the calendar's setting through
  `grid_context`; nothing to change there.

### 3.6 Translations

The verbose name and the three choice labels get French translations in
`locale/fr`, compiled. Claude's suggestion: "étiquettes au-dessus de la
grille"; "Rien", "Légende", "Légende avec filtre".

## 4. Tests

- Options: the package default is `none`; each layer of the chain can set
  `label_display`; an invalid value is skipped with a warning; an invalid
  `CALENDAR_DEFAULTS["label_display"]` is a system check error.
- `none`: none of the four grids renders a legend or a filter; events still
  carry `data-cal-labels` and their colour; the event form still offers the
  category field.
- `legend`: the four grids render the chips with their colours and group
  headings, and no checkbox or `data-cal-label-filter`; a request with
  `label=` is not narrowed.
- `filter`: today's label filtering and rendering tests, unchanged in what
  they assert. They need the calendar set to `filter`, since it is no longer
  the default.
- `{% render_calendar %}` follows the calendar's setting.
- Admin and the Wagtail snippet form offer the field; French labels render.
- The grid render's query count does not grow with the number of events, in
  each of the three choices.
- `make test` and `make test-matrix` pass.

## 5. Docs

- README section 7: "four options" becomes five; a table row for
  `label_display`.
- README section 8: the first paragraph says the legend and filter depend
  on `label_display`; filtering applies only with `filter`.
- README section 6: `label_filter` and `label_legend` added to the names of
  components a set can replace (neither is listed today); a set replacing
  `header_section` whole chooses between them as 3.5 does.
- CHANGELOG, Unreleased (no Breaking entry: the legend and filter were never
  released, and no site uses categories yet):
  - Added: the `label_display` option and the `label_legend` component; the
    existing Added line about labels says the legend and filter show only
    as `label_display` allows.
  - Upgrading (multi_site), step 6: renaud's header override shows nothing
    above the grid unless it includes `label_legend` or `label_filter` as
    the package's `header_section` does, and the calendar's
    `label_display` is set (Wagtail snippet, or `CALENDAR_RULES` for
    renaud's site).

## 6. Out of scope

- A per-page override (decision 3).
- A clickable legend.
- The frozen django CMS plugin: it already renders without
  `cal_label_groups`, so it shows nothing above the grid, as today.
- The sandbox: its demo calendar has no categories.

## 7. Acceptance criteria

- [ ] A calendar can show nothing, a legend, or the legend with its filter
      above the grid, set from the Django admin or the Wagtail snippet.
- [ ] A project can set the choice in `CALENDAR_DEFAULTS` or
      `CALENDAR_RULES`; a calendar's own choice wins.
- [ ] With nothing set anywhere, a calendar shows nothing above the grid.
- [ ] Labels still colour events, appear in summaries and are set in the
      event form, whatever the choice.
- [ ] Only `filter` lets `label=` narrow the grid.
- [ ] `make test` and `make test-matrix` pass.
