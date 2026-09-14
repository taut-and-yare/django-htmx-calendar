# Changelog

All notable changes to this project are documented here.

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
