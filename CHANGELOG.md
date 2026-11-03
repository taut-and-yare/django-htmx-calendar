# Changelog

All notable changes to this project are documented here.

## [0.4.0] — unreleased

### Breaking

- **Minimum versions are Python 3.12 and Django 5.2.** The supported and
  tested range is Python 3.12 to 3.14, Django 5.2, 6.0 and 6.1, and Wagtail
  7.0 to 8.0.
- **django-cotton is no longer used or required.** Components are plain
  templates pulled in with `{% include %}`, and they moved from `components/`
  to `htmx_calendar/components/`.
- **django-crispy-forms is no longer used or required.** The event form is
  laid out by `htmx_calendar/components/event_form_fields.html` and styled by
  the package stylesheet. `AddEventForm` has no `helper` attribute.
- **The day cell no longer takes slot content.** `monthly_day.html` receives
  the day as `d` and includes the new `monthly_day_events.html`.
- Removed two unused templates: `components/calendar_page.html` and
  `components/day_events.html`.
- `calendar_utils.WEEKDAYS_ABBR`, `WEEKDAYS`, `MONTHS_ABBR` and `MONTHS` are
  replaced by `weekday_names(abbreviated=…)` and `month_names(abbreviated=…)`.
- **django CMS support is frozen.** The plugin stays in the package but is not
  maintained or tested.
  `make test-cms`, run by hand on 2026-10-14 with django CMS 5.0.7 (Django 5.2.14, Python 3.11): 2 passed, 0 failed.
- **Settings use the prefix `CALENDAR_`.** `CALENDRIER_BASE_TEMPLATE` is now
  `CALENDAR_BASE_TEMPLATE`. A startup warning lists any `CALENDRIER_*`
  setting still present.
- **The context processor is `htmx_calendar.context_processors.calendar`**,
  and its variable `calendar_base_template`.
- **Template blocks** `calendrier_extra_head`, `calendrier_content` and
  `calendrier_dialog_content` are now `calendar_extra_head`,
  `calendar_content` and `calendar_dialog_content`.
- **`CALENDRIER_PERMISSION_CHECK` is replaced by `CALENDAR_POLICY`**, a policy
  class. `check_permission` and `default_permission_check` are gone; call
  `htmx_calendar.permissions.can(user, action, calendar, event=None)`.
- **Every view checks `view`.** With the default policy nothing changes for
  visitors.
- **Users the policy lets edit see unpublished events in the grids**, marked
  with `data-cal-status`.
- The unused `.calendrier-root` CSS variables are removed.
- **The frozen django CMS plugin shows no view switcher**: it does not pass the calendar's options to the grid, so its embedded calendar offers no view switching and ignores the calendar's `views`. It also skips the `view` check, so a private calendar embedded through it is visible to everyone.
- **`htmx_calendar.views.get_template_for_mode` is removed.** Templates are chosen with `htmx_calendar.templating.template_names(name, template_set)`.
- **The grid context no longer contains `all_modes`.** Template overrides that loop over it should loop over `cal_options.views` (the offered views).
- `Occurrence.categories` is removed; `Occurrence.labels` (a tuple of
  `htmx_calendar.labels.Label`) replaces it. Template overrides that read
  `e.categories` should read `e.labels`.
- Categories sort by their new `order`, then name.
- `occurrences_for_membership_between` no longer reads the membership's
  categories; it takes the occurrence labels as `labels=`
  (`occurrences_for_calendar_between` passes them).
- The grid builders (`get_monthly_context` and the others) take
  `memberships=` (the calendar's memberships the viewer may see) instead of
  `statuses=`, and `occurrences_for_calendar_between` takes `memberships=`
  instead of `include_statuses=`. Without it they show published events
  without an audience of their own.
- The legend lists only labels carried by at least one event the visitor
  can see, so categories no event uses no longer appear.

### Added

- **Events from other apps**: `htmx_calendar.api` (`save_event`,
  `remove_event`, `event_for`) creates, updates and removes events for any
  object, which becomes the event's source. Such events are published,
  read-only in the calendar, and link to their source ("Read more", and Edit
  for editors).
- `htmx_calendar.wagtail_mixins.CalendarEventPageMixin`: a Wagtail page
  becomes a calendar event while it is live, synced from the page's own
  `save()`; `manage.py sync_calendar_events`, run in the same cron as
  `publish_scheduled`, re-syncs what a save cannot see (scheduled expiry,
  bulk unpublish, privacy changes, moves, bulk updates).
- **Event audiences**: an event is as visible as its calendar unless it has
  an audience of its own — logged-in users, or chosen groups — set in the
  event form or the admin. Outside its audience an event leaves no trace.
  Policies gain `visible_memberships(user, calendar, memberships)` and
  `audience_groups(calendar)`, both with defaults.
- Per-calendar options (`views`, `default_view`, `template_set`,
  `label_providers` and `label_display`), resolved through the embed, the
  calendar's field, `CALENDAR_RULES`, `CALENDAR_DEFAULTS` and the package
  defaults. Editable in the Django admin and the Wagtail snippet.
- A calendar can offer a subset of views; `<calendar slug>/` redirects to its
  default view.
- `DefaultPolicy` and `ModelPermissionsPolicy`, and a "Can publish events"
  permission.
- `Event.created_by`, recorded when an event is added through the form.
- `{% calendar_can %}` takes an optional `event`.
- System checks for the `CALENDAR_*` settings.
- **Template sets**: a set replaces some package templates for the calendars
  that use it, chosen per calendar, per project or per embed; a set file can
  extend a package template and replace one block (`event_line`,
  `cell_body`, `header_left`, `header_right`, `form_footer`).
- `{% cal_include "<name>" %}`, which package templates now use for their
  components.
- `{% render_calendar calendar [view=…] [set=…] %}` renders a calendar
  inline. A request's `set` parameter (registered sets only) selects the set
  for that request, and HTMX navigation inside an embed keeps it.
- **Labels**: events are coloured by their first coloured label, the event
  summary lists its labels, and, as each calendar's `label_display` says, a
  legend above the grid shows their colours or also filters it (OR within a
  group, AND across groups, on the server through HTMX). Labels come from
  providers registered in `CALENDAR_LABEL_PROVIDERS`; the built-in
  `categories` provider uses `EventCategory`, which gains `colour` and
  `order` and is editable in the Django admin, as a Wagtail snippet and in
  the event form.
- `label_legend`, the legend without its filter, as a component a set can
  replace.
- A system check (`htmx_calendar.E004`) for `CALENDAR_LABEL_PROVIDERS`.
- **A day of the month grid opens the day view** when the calendar offers
  it, on a phone as on a desktop; event links inside a day stop their click.
  On a phone, a dot marks a day with events. Before, a phone showed no
  events in the month grid and its day buttons did nothing.
- `data-cal-unavailable` on a month-grid day holding an unavailable event and
  on unavailable events in every grid, with `data-cal-day` and
  `data-cal-day-dot`, so hosts restyle with CSS instead of replacing
  templates. The package stylesheet tints an unavailable day lightly.
- The grid header wraps on a narrow screen and has a narrower gutter on a
  phone, so a set customises it through `header_left` and `header_right`
  alone.
- `CALENDAR_EDITABLE_OPTIONS` lists the options editors may set on a
  calendar (every option by default). The admin and the Wagtail snippet leave
  the others out, and a value already stored on a calendar for them is not
  read, so code alone decides them. System check `htmx_calendar.E005`.
- **Without a day view, a day's events open in the modal.** "+N more" and a
  phone's day with events led nowhere when the calendar has no day view, so
  a phone could not reach any event. They open a list of the day's events
  (`/cal/<slug>/day-events/<year>/<month>/<day>/`, template `day_events`),
  narrowed like the grid, each opening its summary.
- **Multi-day events are bars in the month grid.** An event lasting 24 hours
  or more is a bar across its days in each week row it crosses, above the
  days' own events, instead of a line repeated in every day. A day still
  shows two lines: bars take theirs first, and "+N more" counts what does not
  fit, bars included. The grid context gains `weeks` (each with `days`,
  `bars` and `lanes`), and each day `shown_events` and `more_count`, which
  `monthly_day_events` now reads; component `monthly_bars`.
- **An all-day row in the week and day views.** An event lasting 24 hours or
  more is a bar across its days above the hours, which stay for shorter
  ones (an overnight event among them); the row stays in view while the
  hours scroll. Overlapping bars take separate lanes, and a bar running on
  beyond the days shown has a square end. Components `allday_row` and
  `event_bar`; `calendar_utils.day_bars` lays the bars out.
- **Week and day events show their hours and location**: "10:00 – 11:30",
  the title, then the location. The hours are the occurrence's own, so an
  overnight event reads "23:00 – 01:00" on its second day too (it read
  "00:00"). The event is one component, `timegrid_event`, for both views.
- **The week and day views tint a day holding an unavailable event**, as the
  month grid does: a column per day sits behind the hours, with
  `data-cal-day` and `data-cal-unavailable`. The week view gains lines
  between its days.
- **A day's header in the week view opens the day view** when the calendar
  offers it, on a phone as on a desktop.
- Navigation URLs in the grid context: `prev_url`, `next_url` and
  `today_url` from the context builders, and `cal_view_urls` (each offered
  view and its URL at the grid's date). `prev.html`, `next.html`, `today.html`
  and the switchers use them, so each of the first three is one button
  instead of one per view.
- **Visible hours per calendar**: the options `visible_start_hour` and
  `visible_end_hour` set the hours the week and day views show (every hour
  by default), in the admin, the Wagtail snippet, `CALENDAR_RULES` or
  `CALENDAR_DEFAULTS`. `get_daily_context` and `get_weekly_context` take
  `visible_hours`, the calendar's by default. Migration 0020.
- French translations for the new strings (labels, categories, the calendar
  options and the "Can publish events" permission).
- **The policy decides what the Wagtail admin manages.**
  `admin_calendars(request)` returns the calendars a request may manage; the
  calendar and category snippets show nothing else, in the listing, the
  chooser (choose, results, chosen and chosen-multiple) and bulk delete, and
  every view of another calendar or category (edit, delete, copy, usage,
  history and any other view of one object) answers 404.
  `admin_sites(request)` returns the sites the calendar form offers; with
  one, the form hides the field and puts the calendar on it. A category's
  calendar field offers only `admin_calendars`. The defaults are the current
  site's calendars and every site.

### Fixed

- The modal dialog sat in the top-left corner under Tailwind CSS 4.
- "+N more", the week label and two status names were not translated.
- Weekday names were fixed at import time and ignored the request's language.
- The daily view showed a placeholder month panel titled "January 2022".
- A new event's duration reset to 0 when the form came back with an error,
  and an error on the duration had nowhere to appear.
- An event that starts before the shown day, week, month or year and runs
  into it was missing: an overnight event from its second day, a multi-day
  event from every day after the first in the day view, a Sunday-night event
  from the next week.
- **The year view showed no events and its days did nothing.** A dot marks
  each day with events, an unavailable day is tinted (`data-cal-day`,
  `data-cal-day-dot` and `data-cal-unavailable`, as in the month grid), and a
  day opens the day view, else its week, else its month, whichever the
  calendar offers. A month's name opens the month view. Every day also
  carried the date 2021-12-27 in its `<time>`; today's circle was indigo
  instead of the accent colour; day numbers had a leading zero; and the
  bottom-left corner was rounded only in months spanning six weeks.
- Opened without a date, the month view took the month in UTC, so for a few
  hours after midnight on the 1st (in a time zone ahead of UTC) it showed the
  previous month while the day view showed the 1st. It takes today's date in
  the current time zone, as the other views do.
- **The view switcher always opened today's grid**, losing the date shown. It
  opens the chosen view on the day the day view shows; from a week, month or
  year, on today when the period holds it, else on its first day.
- A phone had no way back to today: the Today button is hidden there. The
  phone menu offers Today, so it is shown even for a calendar with one view
  and a visitor who may not add events.
- Previous, next and Today lost the keyboard focus on every click: the grid
  is swapped whole. The buttons have stable ids
  (`<calendar slug>-prev`, `-next`, `-today`), so htmx gives the focus back.
- Nothing showed that a grid was loading. A grid root carries
  `data-cal-grid`, and the package stylesheet dims it while a request sent
  from it is in flight (not for a link that opens the event summary).
- The event summary showed the event's title, location and duration even for
  an occurrence an `EventOccurrenceOverride` changes, while the grid showed
  the occurrence's own. It shows the occurrence's, and passes `title` and
  `location` to `event_detail`.
- A grid URL naming a date that does not exist (`/daily/2026/2/30/`,
  `/monthly/2026/13/`, week 53 of a 52-week year, year 0) failed with a
  server error; it answers 404.
- The titles' `<time datetime>` values were invalid for single-digit months,
  days and weeks (`2026-3-5`, `2026-W3`); they are zero-padded.
- The month view's title had no year ("March"); it is "March 2026", in the
  active language's format. The month grid context gains `name`, the month
  alone, which the year view's month headings use.

### Changed

- **The week view's title gives its dates**, "9 – 15 March 2026" (or
  "30 March – 5 April 2026", "29 December 2025 – 4 January 2026"), instead
  of "Week 11 2026". `calendar_utils.date_range_label` builds it.
- **The week and day views show every hour.** They started at 08:00, and an
  event before then was not shown at all. To keep 08:00, set
  `CALENDAR_DEFAULTS = {"visible_start_hour": 8}`.
- **The Wagtail admin keeps to the current site's calendars on every
  screen**, not only the listing. With the default policy, the chooser, a
  category's calendar field and bulk delete offer only those calendars, and
  editing, deleting or copying another site's calendar or category by its id
  answers 404. A project with one site no longer sees the calendar form's
  site field: the calendar goes on that site. To scope the admin otherwise,
  override `admin_calendars` and `admin_sites` in the policy, not
  `CalendarSnippetViewSet.get_queryset`.
- The package is tested in six environments on every push (GitHub Actions).
- Core and Wagtail tests run without django CMS installed.

### Upgrading from 0.3.x

1. If your project does not use them itself, remove `django_cotton`,
   `COTTON_DIR`, `crispy_forms`, your crispy template pack and the `CRISPY_*`
   settings.
2. Move each template override from `components/<name>.html` to
   `htmx_calendar/components/<name>.html`. An override left at the old path is
   ignored without any error: the page silently falls back to the package's
   template.
3. In those overrides, and in any template of yours that renders a package
   component with `<c-…>`, rewrite each component call as an include. A
   leftover `<c-…>` tag raises `TemplateDoesNotExist` while cotton is
   installed, and is output as raw text once it is not. Attribute names in
   kebab-case become snake_case variable names:

   ```django
   {# 0.3.x #}
   <c-header-section mode=view_mode />

   {# 0.4.0 #}
   {% include "htmx_calendar/components/header_section.html" with mode=view_mode %}
   ```

4. An override of `monthly_day.html` reads the day from `d` (`d.date`,
   `d.is_today`, `d.is_in_current_month`, `d.events`) in place of the `date`,
   `day`, `is_today` and `is_in_current_month` attributes, and includes
   `htmx_calendar/components/monthly_day_events.html` where it had
   `{{ slot }}`.
5. The event form's markup changed. Tests or styles that target crispy's
   markup need updating; field names, ids and labels are unchanged.
6. Rename the settings, the context processor and the template blocks listed
   under Breaking, replace `CALENDRIER_PERMISSION_CHECK` with a
   `CALENDAR_POLICY` class, and run `migrate`.

### Upgrading (multi_site)

1. renaud is on 0.3.1: apply "Upgrading from 0.3.x" above, renames included.
2. Turn `calendrier_permission_check` into a policy, and set
   `CALENDAR_POLICY` to its path:

   ```python
   from htmx_calendar.permissions import ACTION_VIEW
   from htmx_calendar.policy import CalendarPolicy


   class SiteEditorsPolicy(CalendarPolicy):
       def can(self, user, action, calendar, event=None):
           if action == ACTION_VIEW:
               return True
           return user_can_edit_site(user, calendar.site)
   ```

3. renaud's overrides sit at the package paths, so they apply to every site
   of multi_site, naturalistes included, and the package ignores their old
   `components/` paths anyway. The month cells now do what renaud's
   `monthly_grid` and `monthly_day` overrides added (a day opens the day view,
   a phone dot, unavailability markers), so delete those two. Keep the rest
   as a set, in `templates/htmx_calendar/sets/renaud/`, registered with
   `CALENDAR_TEMPLATE_SETS = {"renaud": "Renaud"}`:
   - `header_section` extends the package's and replaces `header_left` and
     `header_right`, which keeps the label legend or filter below it;
   - `daily_grid`, renaud's list, replaced whole, keeps the attributes
     section 6 of the README lists (`cal_embed_vals`, the label
     `hx-include`, and the status, audience and label markers).
   Restyle unavailable days with CSS on `data-cal-unavailable` rather than
   in templates.
4. Choose the set and month and day only from `CALENDAR_RULES` for renaud's
   site (`{"template_set": "renaud", "views": ["monthly", "daily"]}`), and
   leave both out of `CALENDAR_EDITABLE_OPTIONS`, so the snippet neither
   offers them to another site's editors nor lets a stored value override
   the rule.
5. renaud's event form gains a "Categories" field as soon as its calendar
   has categories.
6. Embed renaud's calendar with `{% render_calendar %}` from a calendar the
   page names, instead of a grid URL with a fixed slug.
7. If the sites use groups for event audiences, override
   `audience_groups(calendar)` in their policy so each site's form offers
   only its own groups.
8. Override `admin_calendars(request)` and `admin_sites(request)` in the
   policy so that each editor's Wagtail admin manages only their tenants'
   calendars and sites (superusers every one). The default would scope it by
   `request.site`.
9. Run `migrate`.

## [0.3.1] — 2026-09-14

First release published to PyPI.

### Added

- **Event summary.** Clicking an event opens a read-only summary in the modal
  (`htmx_calendar:event_detail`, `<slug>/event/<pk>/`): the clicked occurrence's
  date and time, location, description and photo, with an Edit button for users
  who may edit. Grid links pass the occurrence as `?start=`. Unpublished events
  are only shown to users who may edit them.
- **Photo upload** in the add and edit form. The modal form now posts
  `multipart/form-data`.
- **`{% calendar_can calendar "add_event" as can_add %}`** template tag, for
  permission checks in templates (needs the `request` context processor).

### Changed

- **`django-cotton` is a declared dependency.** The templates were already built
  from cotton components; it may become optional in a later release.
- **The add form is fetched on demand.** "Add event" loads a fresh form into the
  modal instead of opening one pre-rendered in the page, and the page templates
  no longer include `modal_form.html`. Projects that include it themselves (for
  example in `calendrier_dialog_content`) can remove that include.
- **"Add event" is only shown to users who may add events**, on desktop and in
  the mobile menu, rather than to any logged-in user.
- **Publishing follows the permission check.** A new event is published when the
  user may publish on the calendar (`ACTION_PUBLISH_EVENT`) and pending
  otherwise, instead of depending on `is_staff`.
- `AddEventForm.save()` accepts a `status` for the calendar membership it
  creates; editing an event keeps its existing status.
- The recurrence widget is rebuilt when a form is swapped into the modal.

### Fixed

- **Recurring events added through the modal were saved as one-offs.** The add
  view built the event by hand and ignored the submitted rule; it now saves
  through the form.
- **Saving an edited event did nothing in the browser.** The start date was
  rendered in a format `<input type="datetime-local">` rejects (for example
  `10/09/2026 10:00:00` in French), so the required field looked empty and
  blocked the submit. Fixes #21.
- Removed dead code that read a `category_ids` field the form does not have.

## [0.3.0] — 2026-09-12

### Added

- `{% htmx_calendar_assets %}` template tag, rendering the package stylesheet
  and script for projects that embed calendar fragments in their own base
  template.
- French translation catalog; UI strings are marked for translation.

### Fixed

- The Today button targets the current view mode.
- The JavaScript keeps working after HTMX swaps, and no longer hardcodes a
  French title for unavailable slots.

## [0.2.0] — 2026-05-25

### Added

- `Event.photo` image field; Pillow is now a dependency.

### Changed

- **Renamed the app from `calendrier` to `htmx_calendar`.** Migration 0010
  renames the database tables and content types. Setting names keep their
  `CALENDRIER_` prefix.
- Dropped the `django-htmx` dependency: HTMX requests are detected from the
  `HX-Request` header.
- Extracted a service layer for occurrence expansion and view contexts.

### Fixed

- Self-contained, vanilla JavaScript modal.
- djangoCMS plugin rendering; its migration only runs when djangoCMS is
  installed.

## [0.1.0] — 2026-05-21

Initial release: monthly, weekly, daily and yearly views; recurring events;
per-calendar status workflow; pluggable permissions; optional djangoCMS and
Wagtail integrations.
