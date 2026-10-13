# Release 0.4.0: one trunk, a tested range, no template-layer dependencies

**Date:** 2026-10-13
**Status:** Draft, awaiting owner review
**Scope:** The first of four specs. The other three are listed in section 7.

## 1. Purpose

Two projects depend on this package:

- **multi_site** runs it in production for the renaud site, pinned to
  `django-htmx-calendar==0.3.1` from PyPI, on Python 3.12, Django 6.0 and
  Wagtail 7.3. A second site in that project (naturalistes) will use it soon.
- **saint-laurent-le-minier.fr** is being rebuilt on Python 3.14, Django 6.0
  and Wagtail 8.0, and its agenda is waiting for this package.

Release 0.4.0 gives both a base they can build on:

1. The repository has one line of history that contains everything published.
2. The package declares the versions it supports and tests every one it
   declares.
3. A host no longer has to adopt django-cotton, `COTTON_DIR` or a
   crispy-forms template pack to use the calendar.
4. A handful of defects that need no design are fixed.

It adds no features. Styling, the phone layout, compact variants, the host
API and the Wagtail page and block are later specs.

## 2. Where things stand

### 2.1 Two lines of history

The repository forked at tag `v0.2.0` (`a9b48e2`).

| Line | Tip | On GitHub | Contents since the fork |
|---|---|---|---|
| Released line, branch `feat/calendar-renaud-launch` | `2748d0d`, tagged `v0.3.1` locally | Branch is at `91fd9a1`, one commit behind. The `v0.3.1` tag is not pushed. | All package work: event summary, photo upload, French catalogue, `calendar_can` and `htmx_calendar_assets` tags, versions 0.3.0 and 0.3.1. This is what PyPI serves. |
| Local `main` | `643e07c` | `main` is at `a9b48e2` (`v0.2.0`); 28 commits are unpushed. | No package features. Tests moved to `tests/` with separate settings for core, django CMS and Wagtail; a fix to migration 0009; Makefile, `tox.ini`, three sandboxes, `CLAUDE.md`, two design specs. |

A trial merge of the two produces four conflicts, all mechanical:
`.gitignore`, and three files of the released line's test suite that sit in a
directory `main` moved (`test_views.py`, `test_templatetags.py`,
`permission_checks.py`).

### 2.2 What the released line requires of a host

- django-cotton, with the project-wide setting `COTTON_DIR = "components"`.
  The 0.3.1 README does not mention the setting.
- django-crispy-forms with a template pack, which is also a project-wide
  choice.
- Tailwind CSS 4 utilities and a theme colour named `accent`, because the
  templates are written with them. This spec does not change that.

### 2.3 What the dependencies declare (PyPI, 2026-10-13)

| Package | Django | Python |
|---|---|---|
| Django 6.1.2 | n/a | 3.12 to 3.14 |
| Wagtail 8.0 | 5.2, 6.0, 6.1 | 3.10 to 3.14 |
| Wagtail 7.3.4 | 4.2, 5.2, 6.0 | 3.10 to 3.14 |
| Wagtail 7.0.9 (LTS) | 4.2 to 5.2 | 3.9 to 3.13 |
| django-recurrence 1.14 | 4.2, 5.2, 6.0 | 3.9 to 3.13 |

django-recurrence declares neither Python 3.14 nor Django 6.1. A run of
`main`'s tests on Python 3.14 passed in the Saint-Laurent project; nothing has
been run on Django 6.1.

## 3. Decisions

| # | Decision | Reason |
|---|---|---|
| 1 | The released line becomes the trunk; `main`'s tooling is merged into it. | It is what is published. `main` holds no package code except one migration fix. |
| 2 | History is joined by a merge, not a rebase. | One conflict resolution, nothing rewritten, no force-push, and `v0.3.1` stays valid. |
| 3 | Supported range: Python 3.12 to 3.14; Django 5.2, 6.0, 6.1; Wagtail 7.0 to 8.0. | Anchored on the current LTS releases, and covers both hosts. |
| 4 | Lower bounds only, no upper caps. | A cap stops a host from upgrading before anyone has tested. A test environment finds the problem instead. |
| 5 | Declared means tested. If an environment cannot be made to pass because of a dependency, the declared range narrows. | A declaration nobody ran is how 0.3.1 came to claim Django 4.2 and Wagtail 5.0. |
| 6 | django CMS support is frozen: kept in the package, removed from the declared range, the tests that run by default, CI and the README. | The owner is not working on it soon. |
| 7 | django-crispy-forms is removed. | It renders one form, and costs hosts two dependencies and a project-wide setting. |
| 8 | django-cotton is removed. Component templates move to `htmx_calendar/components/`. | It costs hosts a dependency and `COTTON_DIR`, and puts the package's templates in the namespace of the host's own components. |
| 9 | Component paths are flat, with no per-variant directory. | Variants can later be layered as overrides that fall back to these paths, so the paths should not move again. |
| 10 | Both removals ship in 0.4.0, with the trunk and the matrix. | Saint-Laurent starts on a release that never needed cotton or crispy, and multi_site upgrades once. |
| 11 | Pushing, tagging and publishing to PyPI are the owner's steps. | They are outward-facing and hard to undo. |

## 4. Design

### Order of work

The order matters, because the conversion check needs cotton still in place:

1. Join the two lines (4.1) and get the existing suites passing.
2. Split the extras and define the six environments (4.2), so every later
   step can be run on the whole range.
3. Conversion check, then remove cotton (4.3, 4.5).
4. Remove crispy (4.4).
5. Small fixes (4.6).
6. django CMS targets, docs and release notes (4.7, 4.8).

Each removal takes its package out of `pyproject.toml` when it lands; section
4.2 describes the final state.

### 4.1 One trunk

1. Create branch `release/0.4.0` at `2748d0d` (the released line's tip).
2. Merge local `main` into it. The released line is the first parent.
3. Resolve the conflicts:
   - `.gitignore`: keep the entries of both sides.
   - `htmx_calendar/tests/test_views.py` (changed on the released line,
     deleted on `main`): port the released line's additions into
     `tests/core/test_views.py`, then delete the old file.
   - `test_templatetags.py` and `permission_checks.py`: move to `tests/core/`
     and update the dotted paths that name them.
   - `README.md`, `pyproject.toml`, `CHANGELOG.md`, `ROADMAP.md`: the released
     line's content wins; sections 4.2 and 4.8 say what changes after that.
4. Bring every ported test in line with `CLAUDE.md`: the `settings` fixture
   instead of `override_settings`, pytest-django fixtures instead of
   hand-built clients, imports at module top level.
5. Move the test base template out of the package. Today
   `htmx_calendar/templates/htmx_calendar/tests/test_base.html` ships in the
   wheel. It moves to `tests/templates/`, which the test settings add to
   `TEMPLATES["DIRS"]`.
6. All remaining work in this spec happens on `release/0.4.0`. When the owner
   accepts it, `main` fast-forwards to the branch.

After step 3 the directory `htmx_calendar/tests/` must not exist, and
`make test-core` and `make test-wagtail` must pass before anything else
starts.

The owner's steps, not part of the implementation: push `main`; push the
`v0.3.1` tag (it points at `2748d0d`); tag and push `v0.4.0`; build and upload
to PyPI; delete `feat/calendar-renaud-launch`.

### 4.2 Supported range and test environments

**`pyproject.toml`**

- `version = "0.4.0"`, `requires-python = ">=3.12"`.
- Runtime dependencies: `Django>=5.2`, `django-recurrence>=1.14`,
  `Pillow>=9.0`. The Pillow bound is unchanged.
- Extras:
  - `wagtail = ["wagtail>=7.0"]`
  - `cms = ["django-cms>=5.0"]`, frozen (section 4.7)
  - `test`: pytest, pytest-django, pytest-cov
  - `dev`: the `test` and `wagtail` extras plus tox
- Classifiers for Python 3.12 to 3.14, Django 5.2, 6.0 and 6.1, and Wagtail 7
  and 8.
- `[tool.ruff] target-version = "py312"`.

**Six test environments**, defined in `tox.ini`:

| Environment | Python | Django | Wagtail | Why it is there |
|---|---|---|---|---|
| `py312-dj52` | 3.12 | 5.2 | none | LTS floor |
| `py313-dj60` | 3.13 | 6.0 | none | middle |
| `py314-dj61` | 3.14 | 6.1 | none | newest of everything |
| `py312-dj52-wagtail70` | 3.12 | 5.2 | 7.0 | LTS pair, the oldest supported |
| `py312-dj60-wagtail73` | 3.12 | 6.0 | 7.3 | multi_site's stack |
| `py314-dj60-wagtail80` | 3.14 | 6.0 | 8.0 | Saint-Laurent's stack |

- Each environment pins the minor versions named in its row and takes their
  latest patch releases.
- The three core environments install the `test` extra only and run
  `tests/core/` with `tests.settings.base`. Neither Wagtail nor django CMS is
  installed in them.
- The three Wagtail environments install `test` and `wagtail` and run
  `tests/core/` and `tests/integration/wagtail/` with
  `tests.settings.wagtail`. django CMS is not installed in them. Running the
  core tests there too means "passes on Saint-Laurent's stack" covers the
  whole suite.

**Where they run**

- `.github/workflows/tests.yml` runs the six on every push to `main` and
  `release/**` and on every pull request, one job per environment.
- `make test-matrix` runs them locally through tox. It needs `python3.12`,
  `python3.13` and `python3.14` on the path.
- `make test` stays the quick run in the development virtualenv:
  `test-core` and `test-wagtail`.

**When an environment fails for a reason outside this package**, report it to
the owner with the failing output, and narrow the declared range to what
passes. Do not skip or mark tests as expected failures to make it green.

### 4.3 Rendering tests and the conversion check

Today no test renders a component: the test settings do not load cotton, so
`<c-…>` tags pass through as text and view tests assert on context only. A
broken template passes the suite. That has to change before templates are
converted.

**Conversion check** (temporary, lives only inside this work):

1. On the unified trunk, with markup untouched, add django-cotton to the test
   settings exactly as a host configures it.
2. Render each of the four views (monthly, weekly, daily, yearly) for a fixed
   date, as a full page and as an HTMX fragment, as an anonymous visitor and
   as a user who may add events: sixteen renders. The calendar holds one day
   with three events, one event with `show_time`, one unavailability and one
   recurring event.
3. Save each response body with whitespace normalised: runs of whitespace
   collapsed to one space, and whitespace between tags dropped.
4. Convert the templates (section 4.5). The sixteen renders must equal the
   saved ones.
5. Remove cotton from the test settings and from the dependencies. The
   renders must still be equal.
6. Delete the saved files.

Any difference that is not whitespace is examined. It is either fixed or
recorded in the commit message as accepted, with the reason.

**Tests that stay:** for each view, page and fragment, a test asserts status
200, the grid's root element id, an event title, and that the body contains
no `<c-` and no unrendered template syntax.

The event form is not part of the conversion check, because section 4.4
changes its markup on purpose.

### 4.4 Removing crispy-forms

**Today:** `AddEventForm.__init__` builds a crispy `FormHelper` and `Layout`.
The layout interleaves field names with raw HTML: the show and hide wrappers,
and a duration widget whose markup and Tailwind classes are a Python string.
`modal_form.html` renders it with `{% crispy form %}`.

**After:**

- `AddEventForm` is a plain `ModelForm`. Its constructor (`calendar=`),
  `save(status=)`, `clean_dtstart` and `media` are unchanged. The `helper`
  attribute is gone.
- The layout lives in templates:

  | Template | Role |
  |---|---|
  | `htmx_calendar/modal_form.html` | The modal chrome, as today. Includes the fields template where `{% crispy form %}` was. |
  | `htmx_calendar/components/event_form_fields.html` | Non-field errors, then the fields in today's order (`unavailability`, `event_type`, `title`, `dtstart`, `recurrences`, `duration`, `location`, `description`, `photo`), inside today's wrappers. |
  | `htmx_calendar/components/form_field.html` | One field: label with required marker, widget, help text, errors. Branches on `field.widget_type` for checkbox and radio fields. |
  | `htmx_calendar/components/duration_field.html` | The number input, the unit select and the hidden `duration` input. |

- The JavaScript hooks are a contract and are kept exactly:
  `data-cal-event-form`, `data-cal-hide-if-unavail`,
  `data-cal-show-if-recurrent`, `data-cal-duration`, `data-cal-duration-val`,
  `data-cal-duration-unit`, and the field names `event_type`,
  `unavailability`, `title` and `duration`.
- The duration widget reads its value from the bound field. Today it reads
  the saved instance, so a new event's duration resets to 0 when the form
  comes back with a validation error, and an error on the duration field has
  nowhere to appear. Both are fixed by this move.
- Form controls are styled by rules in `htmx_calendar.css`, scoped to
  `[data-cal-event-form]`: width, border, radius and padding for inputs,
  selects and textareas; labels; help text; errors. No class is set in
  Python and the form needs no Tailwind. These rules are not in a cascade
  layer, so they apply over a host's Tailwind reset.
- `django-crispy-forms` leaves the dependencies and `crispy-bootstrap5`
  leaves the test dependencies. `crispy_forms`, `crispy_bootstrap5` and the
  `CRISPY_*` settings leave the test settings.

**Tests:** the add and edit forms render every field with its label; a
required-field error and a duration error are shown; an invalid submission
keeps the submitted duration; the existing form and view tests still pass.

Editors on renaud will see field styling that differs slightly from the
crispy-tailwind pack they have today.

### 4.5 Removing django-cotton

Cotton use is light: seventeen component calls with simple attributes, and
one slot.

**Paths.** Components move out of the global `components/` namespace:

| 0.3.1 | 0.4.0 |
|---|---|
| `components/calendar_label.html` | `htmx_calendar/components/calendar_label.html` |
| `components/daily_grid.html` | `htmx_calendar/components/daily_grid.html` |
| `components/header_section.html` | `htmx_calendar/components/header_section.html` |
| `components/mode_toggle.html` | `htmx_calendar/components/mode_toggle.html` |
| `components/monthly_day.html` | `htmx_calendar/components/monthly_day.html` |
| `components/monthly_grid.html` | `htmx_calendar/components/monthly_grid.html` |
| `components/monthly_table_header.html` | `htmx_calendar/components/monthly_table_header.html` |
| `components/next.html` | `htmx_calendar/components/next.html` |
| `components/prev.html` | `htmx_calendar/components/prev.html` |
| `components/today.html` | `htmx_calendar/components/today.html` |
| `components/weekly_grid.html` | `htmx_calendar/components/weekly_grid.html` |
| `components/weekly_table_header.html` | `htmx_calendar/components/weekly_table_header.html` |
| `components/yearly_grid.html` | `htmx_calendar/components/yearly_grid.html` |
| `components/yearly_month.html` | `htmx_calendar/components/yearly_month.html` |
| `components/calendar_page.html` | deleted |
| `components/day_events.html` | deleted |

The two deleted templates are referenced by no template and no view.
`calendar_page.html` is 76 KB of demonstration markup.

**Calls.** `<c-name attr=value />` becomes
`{% include "htmx_calendar/components/name.html" with attr=value %}`.
Includes inherit the surrounding context, as cotton components did.
Attributes written in kebab-case become snake_case variable names.

**The slot.** `monthly_day.html` wraps the day's event list, which
`monthly_grid.html` passes as slot content. It becomes two templates:

- `monthly_day.html` renders the cell and receives the day (`d`). It
  includes:
- `monthly_day_events.html` (new), which renders that day's event list and
  the "+N more" line.

A host can override either one. Passing the day itself replaces the four
attributes passed today, provided the conversion check still passes.

**Other references to update:** `views.get_template_for_mode` returns
`htmx_calendar/components/{mode}_grid.html` for HTMX requests; the django CMS
template `cms_monthly_calendar.html` includes the monthly grid by its new
path; test assertions on template names.

`django-cotton` leaves the dependencies. The package directory
`htmx_calendar/templates/components/` no longer exists.

### 4.6 Small fixes

These are done after the conversion check, because some change rendered
output.

1. **Dialog position.** Add `margin: auto` to `#cal-dialog` in
   `htmx_calendar.css`. Tailwind 4 resets the margin browsers give a modal
   `<dialog>`, which leaves it in the top-left corner. The rule restates the
   browser default, so it changes nothing for hosts without that reset.
   Verify in a browser with a throwaway page, not committed, that loads
   Tailwind 4 and the package stylesheet: first reproduce the corner position
   without the rule, then confirm the dialog is centred with it.
2. **Strings still in English.**
   - "+N more" in the monthly grid: marked for translation with plural
     forms; French "+1 autre", "+N autres".
   - The weekly label `f"Week {week} {year}"` in `calendar_utils.py`: marked
     for translation; French "Semaine 12 2026".
   - "Published" and "Rejected" have empty French entries: "Publié",
     "Rejeté".
   - The catalogue is regenerated and compiled. A test renders the monthly
     and weekly views under `fr` and asserts the French strings.
3. **Weekday and month names follow the request's language.**
   `calendar_utils.py` computes `WEEKDAYS_ABBR`, `WEEKDAYS`, `MONTHS_ABBR`
   and `MONTHS` once at import, in whatever language is active then. They
   become functions called when a context is built. The context key
   `WEEKDAYS_ABBR` keeps its name. A test builds the monthly context under
   `en` and under `fr` and asserts the names differ.
4. **Placeholder panel in the daily view.** From the `md` breakpoint up,
   `daily_grid.html` shows a hard-coded month panel titled "January 2022"
   with two buttons that do nothing. It is removed and the day's time grid
   takes the full width. A test asserts the daily view no longer contains
   it.
5. **Dead markup.** Remove the commented-out block at the end of
   `monthly_grid.html`.
6. **Visitors and the event summary.** The existing test that an anonymous
   visitor sees a published event's summary asserts only the title. Extend
   it to assert the description and the photo URL.

### 4.7 django CMS: frozen

- **Kept, untouched:** `cms_plugins.py`, migration 0009 (with `main`'s fix
  that checks `INSTALLED_APPS`), `cms_monthly_calendar.html` apart from the
  include path in section 4.5, `tests/integration/cms/`,
  `tests/settings/cms.py`, `sandbox/djangocms/`, and the `cms` extra.
- **Absent from:** the classifiers, `tox.ini`, CI, `make test`, `make dev`,
  `make migrate`, `make seed`, and the `dev` extra.
- **Still reachable by hand:** `make setup-cms` (install the `cms` extra,
  migrate and seed the CMS sandbox), `make test-cms`, `make serve-cms`.
- **README:** one line in place of the django CMS section, saying the plugin
  is not maintained at present and was last tested with 0.3.1.

No automated run covers django CMS. At the end of the work, run
`make test-cms` once by hand and record the result in the CHANGELOG. If the
frozen tests fail after the template move, that is recorded and not fixed
here.

### 4.8 Docs, sandboxes and release notes

**README**

- Starts from the released line's text, with `main`'s Development section
  added.
- The work-in-progress banner is replaced by one line: 0.x releases may
  change templates and settings between minor versions.
- Requirements match section 4.2. Cotton and crispy are gone from the
  requirements, `INSTALLED_APPS` and the text.
- "Overriding components" describes the new paths and plain includes.
- A short section states the styling requirement as it is today: the
  templates use Tailwind CSS 4 utilities and a theme colour `accent`, and the
  host's Tailwind build must scan the package's template directory. It gives
  the command that prints that directory
  (`python -c "import htmx_calendar, pathlib; print(pathlib.Path(htmx_calendar.__file__).parent / 'templates')"`).
  It says this is interim.
- The "CSS custom properties" section is removed. It documents variables on
  `.calendrier-root`, a class no template applies, so they have no effect.

**CHANGELOG, 0.4.0**

- Breaking: Python 3.12 and Django 5.2 are the minimum; cotton and crispy
  removed; component paths moved; two unused templates deleted; the name
  constants in `calendar_utils` replaced by functions; django CMS frozen.
- An "Upgrading from 0.3.x" section with the path table, the tag-to-include
  rule, and the settings a host may drop.
- Fixed: the items of section 4.6 and the duration fixes of section 4.4.

**ROADMAP:** updated to match. **The two May 2026 specs** in
`docs/superpowers/specs/` get a status line saying which parts this spec
supersedes (cotton removal, with flat paths) and that the rest is input to
the rendering spec.

**Sandboxes.** `sandbox/plain` and `sandbox/wagtail` must serve
`/cal/demo/monthly/` with rendered components and a working add-event form.
Their base templates load Bootstrap and no Tailwind, so the calendar is
unstyled there. `sandbox/README.md` says so. Making the sandboxes show the
calendar styled belongs to the rendering spec.

## 5. What changes for each host

**saint-laurent-le-minier.fr** installs 0.4.0 and needs, project-wide:
`django.contrib.sites` with `CurrentSiteMiddleware`, the `recurrence` app, the
`request` and `calendrier` context processors, the URL include and
`/jsi18n/`, served media, and htmx on the page. It also needs Tailwind 4 with
an `accent` colour, scanning the package's templates. It needs neither cotton
nor crispy.

**multi_site** upgrades from 0.3.1:

- renaud's four overrides (`monthly_grid`, `monthly_day`, `daily_grid`,
  `header_section`) are rewritten as plain templates at the new paths. This
  is work in the multi_site repository, outside this spec.
- cotton and crispy stay installed there only if multi_site uses them for
  its own templates and forms.
- Its end-to-end tests may need new selectors for the event form.

**Not solved by 0.4.0:** a template override still applies to every site of a
multi-site project. Per-site template sets belong to the rendering spec.

## 6. Risks

| Risk | Handling |
|---|---|
| django-recurrence fails on Django 6.1 or Python 3.14. | Decision 5: report and narrow the range. |
| The core tests need settings Wagtail expects when run under `tests.settings.wagtail`. | Add them to `tests/settings/wagtail.py`. |
| Wagtail 8 breaks `wagtail_hooks.py` or `wagtail_blocks.py`. Only two thin tests cover them. | Fix what the environment shows. Deeper Wagtail coverage is the Wagtail spec. |
| Includes render differently from cotton in more than whitespace. | The conversion check, section 4.3. |
| The package's unlayered form rules clash with a host's own form styles inside the dialog. | They are scoped to `[data-cal-event-form]`. Check in multi_site when it upgrades. |

## 7. Out of scope

Later specs, in the intended order:

1. **Rendering.** The styling contract (a compiled stylesheet, or documented
   Tailwind requirements); variants and per-site template sets; the phone
   layout; a compact calendar; `{% render_calendar %}`; styled sandboxes.
2. **Host API.** Upcoming occurrences; a supported way to create events in
   code; rich-text descriptions.
3. **Wagtail.** Site scoping including the chooser; a block that renders a
   calendar; a page type.

Noticed while reading, left for those specs:

- `show_time` is a model field but is not in the event form.
- The Wagtail snippet chooser is not filtered by site; only the snippet
  listing is.
- Event descriptions are plain text and are escaped on output.
- Four `*_swap_*` views return 501.
- Settings still carry the `CALENDRIER_` prefix.

## 8. Acceptance criteria

- [ ] `release/0.4.0` contains `2748d0d` and `main`'s tip as ancestors; no
      commit was rewritten.
- [ ] `htmx_calendar/tests/` and `htmx_calendar/templates/components/` do
      not exist. No test template ships in the wheel.
- [ ] All six tox environments pass locally. The GitHub Actions workflow is
      in place; its first run happens when the owner pushes.
- [ ] No environment has django CMS installed. The core environments have no
      Wagtail installed.
- [ ] `pyproject.toml` declares the range of section 4.2 and nothing beyond
      what passed.
- [ ] Neither `django-cotton` nor `django-crispy-forms` is a dependency, and
      no file in `htmx_calendar/` imports or loads either.
- [ ] The sixteen conversion renders matched before the saved files were
      deleted; differences, if any, are recorded.
- [ ] Render tests exist for all four views, page and fragment.
- [ ] The event form renders, validates, keeps a submitted duration after an
      error, and still drives the JavaScript behaviours.
- [ ] The six fixes of section 4.6 are done, with the tests that section
      names, and the dialog was checked in a browser.
- [ ] `make test-cms` was run once by hand and its result is in the
      CHANGELOG.
- [ ] Under `fr`, the monthly and weekly views show no "more" and no "Week".
- [ ] README, CHANGELOG and ROADMAP match the release. The README does not
      mention cotton, crispy or `.calendrier-root`.
- [ ] `sandbox/plain` and `sandbox/wagtail` serve the monthly view and the
      add-event form.
- [ ] Nothing was pushed, tagged or published by the implementation.
