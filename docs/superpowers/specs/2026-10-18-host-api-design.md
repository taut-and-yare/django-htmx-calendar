# Host API: events from other apps

**Date:** 2026-10-18
**Status:** Approved in conversation, awaiting owner review of this document
**Builds on:** `2026-10-15-extension-points-design.md` (labels, policy), `2026-10-17-event-visibility-design.md` (audiences), merged on `main`

## 1. Purpose

Another app must be able to put its own objects in a calendar without any
calendar UI: the driving case is a blog on a Wagtail site (Saint-Laurent)
whose posts can be marked as events. The blog owns the data; the calendar
follows it. The package stays generic: any Django app can call the same API
from its own code, and the Wagtail integration is an optional mixin.

No Django signals: syncing happens through explicit calls from the code that
owns the action (the owner finds signals invisible).

## 2. Decisions

| # | Decision | Reason |
|---|---|---|
| 1 | Scope: creating, updating and removing events from code, the event's link to its source, synced events read-only in the calendar, a Wagtail page mixin | What the blog case needs; upcoming events and rich text are separate specs |
| 2 | A synced event belongs to its source: it is edited there, never in the calendar | One owner per piece of data |
| 3 | A synced event copies no description (and no image); its summary links to the source | The source is the content |
| 4 | Clicking a synced event opens the usual summary, with a "Read more" link and, for editors, an Edit link to the source's editor | One click behaviour in every calendar |
| 5 | A package API plus a Wagtail page mixin that calls it from the page's own `save()` and a `GenericRelation` for deletes | Explicit, visible in the host's class; no signals; Wagtail hosts write almost nothing. Not `publish()` / `unpublish()`: Wagtail's admin edit and unpublish views run their actions directly, bypassing those methods, while every path that changes a page's live content ends in a full `save()` of the page |
| 6 | The source's URLs are asked for at render time, not stored | A renamed or moved source never leaves a stale link |
| 7 | Synced events are published in their calendars | Publishing the source is the approval |
| 8 | The mixin derives the audience from the page's privacy setting | A members-only post gives a members-only event |

## 3. Design

### 3.1 Data model

`Event` gains a generic link to its source:

- `source_type`: foreign key to `contenttypes.ContentType`, null, blank,
  `on_delete=CASCADE`.
- `source_id`: char (64), blank (ids stored as text, so non-integer primary
  keys work).
- `source`: `GenericForeignKey("source_type", "source_id")`.
- A unique constraint on `(source_type, source_id)` for rows with a source:
  a source has at most one event.

One migration. Existing events have no source and are unchanged.

### 3.2 API — `htmx_calendar.api`

```python
def save_event(source, *, calendars, title, start, duration=60, location="",
               show_time=False, audience="", audience_groups=(),
               categories=None) -> Event: ...
def remove_event(source) -> None: ...
def event_for(source) -> Event | None: ...
```

- `save_event` creates the event of `source`, or updates it when it exists.
  It sets `title`, `dtstart=start`, `duration` (minutes), `location`,
  `show_time`, `audience` and `audience_groups`; the event is one-off
  (recurrences: a single date at `start`) with an empty description, no
  photo and `unavailability=False`.
- `calendars` (one or several `Calendar`): the event ends up a member of
  exactly these calendars, memberships added or removed as needed, each
  **published**. All calendars must belong to one site, which becomes the
  event's site; otherwise `ValueError` and nothing is saved.
- `categories`: `None` keeps the event's categories; a list of slugs sets,
  in each of its calendars, the categories with those slugs (slugs a
  calendar lacks are ignored).
- `remove_event` deletes the event of `source` and its memberships; it does
  nothing when there is none.
- `event_for` returns the event of `source`, or `None`.
- Each call is one transaction.

### 3.3 The source's links

A source may define:

- `get_calendar_event_url(request) -> str`: the page visitors read. Without
  it, `get_absolute_url()` is used when defined; otherwise there is no link.
- `get_calendar_event_edit_url(request) -> str`: where editors edit it.
  Without it, synced events have no Edit link.

### 3.4 Synced events in the calendar

- **Summary:** title, date and time, location, labels and (for editors) the
  "Visible to" line, as today; no description; a "Read more" link to the
  source's URL (a full page load, not loaded into the modal); for users who
  may edit, "Edit" links to the source's edit URL. When the source no longer
  exists, the links are omitted, and users who may delete events get a Delete
  button: an orphan synced event can be deleted from its summary.
- **Edit view:** for a synced event, a GET from a user who may edit
  redirects to the source's edit URL (an `HX-Redirect` for HTMX requests), or
  answers 403 when the source has none; a POST answers 403.
- **Delete view:** a synced event answers 403 (after the visibility check,
  which keeps answering 404 for hidden events).
- **Django admin:** `EventAdmin` lists the source and shows `source_type` /
  `source_id` read-only. Changes made there are overwritten by the next
  sync (documented).
- **Grids:** unchanged; synced events follow visibility, labels and
  filtering like any event.

### 3.5 Wagtail: `htmx_calendar.wagtail_mixins.CalendarEventPageMixin`

An abstract model mixin, imported only by Wagtail hosts:

```python
class BlogPage(CalendarEventPageMixin, Page):
    content_panels = Page.content_panels + [
        ...,
        *CalendarEventPageMixin.calendar_event_panels,
    ]
```

- **Fields:** `event_calendar` (foreign key to `Calendar`, null, blank,
  `SET_NULL`), `event_start` (datetime, null, blank), `event_end` (datetime,
  null, blank; defaults to one hour after the start), `event_location`
  (char, blank). The host makes the migration.
- **Panels:** `calendar_event_panels`, a "Calendar" `MultiFieldPanel` with
  the four fields.
- **Validation (`clean`):** a calendar without a start, or a start without a
  calendar, is an error; the end must be after the start, and the event
  must last at most 32,767 minutes (the `duration` field's limit).
- **`calendar_events`:** a `GenericRelation` to `Event` on the source
  fields, so deleting a page (or a parent of it) deletes its event through
  Django's delete cascade.
- **`save(*args, **kwargs)`:** calls `super().save(*args, **kwargs)`; when it
  was a full save (no `update_fields`), calls `self.sync_calendar_event()`.
  Wagtail writes a page's live content only through full saves — publishing
  a revision saves the published copy (`PublishRevisionAction`), unpublishing
  saves the page with `live=False` (`UnpublishPageAction`, also for each
  descendant when unpublishing with "include descendants"), and the
  scheduler goes through the same actions — while drafts are saved with
  `update_fields` (`save_revision`), so drafts never reach the calendar.
  Covers the Publish and Unpublish buttons, workflow approval, scheduled
  publishing, and page creation. It does not see scheduled expiry or moving
  a page (see 3.6).
- **`sync_calendar_event()`:** if the page is live and has a calendar and a
  start, `save_event(self, **self.get_calendar_event_data())`; otherwise
  `remove_event(self)`.
- **`get_calendar_event_data()`:** returns the `save_event` arguments:
  `calendars=[self.event_calendar]`, `title=self.title`, `start`, `duration`
  (from the end), `location`, `show_time=True`, and the audience from the
  page's view restrictions: none → `""`; logged-in users →
  `"authenticated"`; groups → `"groups"` with those groups; password →
  `"groups"` with no group (editors only). It sends no `categories`. Hosts
  override it (e.g. map tags to category slugs, add a calendar).
- **Links:** `get_calendar_event_url(request)` returns `self.get_url(request)`;
  `get_calendar_event_edit_url(request)` returns the Wagtail admin edit URL
  of the page.

### 3.6 Repair: `manage.py sync_calendar_events`

Runs `sync_calendar_event()` on every page whose class uses the mixin.
Covers what `save()` cannot see: scheduled expiry, the admin's bulk
unpublish, privacy (view restriction) changes, moves under a restricted
section, and bulk changes made with `QuerySet.update()` or raw SQL. Run it
after `publish_scheduled` in the same cron. Safe to run at any time
(idempotent). Available only when Wagtail is installed. A page that fails to
sync is reported and the others are still synced; the command then exits
with an error.

### 3.7 Labels on synced events

- `save_event(…, categories=[slugs])` sets the built-in categories; the
  mixin sends none by default, so a host maps its own data in
  `get_calendar_event_data()`.
- A host's own label provider over its tag model labels synced events with
  no extra code.

## 4. Tests

- **API:** create, then update the same event; move between calendars;
  calendars of two sites refused, nothing saved; categories set and left
  alone; audience and groups passed through; `remove_event` with and
  without an event; `event_for`; a failure inside `save_event` leaves
  nothing half-saved.
- **Calendar UI:** the summary of a synced event shows "Read more" (source
  URL, `get_absolute_url` fallback) and editors' Edit link; no description;
  a vanished source gives a summary without links; the edit view redirects
  editors (and answers 403 without an edit URL, and to POSTs); delete
  answers 403; the admin shows the source read-only.
- **Wagtail**, with a test page model using the mixin: publishing (through
  `revision.publish()` and through `PublishPageRevisionAction`, as the admin
  edit view does) creates the event; saving a draft does not change it;
  republishing after an edit updates it; clearing the event fields and
  republishing removes it; unpublishing through `UnpublishPageAction`, as
  the admin does, removes it, also for a descendant unpublished with its
  parent; deleting the page and deleting its parent remove it; scheduled
  publishing syncs; privacy maps to the audience (login, groups, password);
  the validation errors; the management command repairs a privacy change.
- All on the six tox environments.

## 5. Docs

- README, a new section "Events from other apps": the API, the source link
  methods, the Wagtail mixin with a blog example, labels, the command and
  the known gaps, and the note that synced events skip the calendar's
  moderation and that admin edits are overwritten.
- CHANGELOG: Added (the API, the source link, the mixin, the command).

## 6. Out of scope

- Upcoming events (a separate spec).
- Rich-text descriptions; copying a source's text or image into the event.
- Several calendars from the mixin without overriding
  `get_calendar_event_data()`.
- Wagtail page copies and aliases (a copy gets its own event when it is
  published).

## 7. Risks

| Risk | Handling |
|---|---|
| A Wagtail path changes privacy, or a host bulk-updates pages, without saving them | The repair command; documented gaps |
| A future Wagtail version changes how it saves pages | The tests drive the real actions the admin uses (publish, unpublish with descendants, scheduler), so a change shows up as a failing test |
| A host full-saves a live page with unpublished changes in memory | The event follows what was written to the database, which is what visitors see |
| An editor changes a synced event in the Django admin | Overwritten at the next sync; documented; source fields read-only |
| A host deletes sources with `QuerySet.update()` or raw SQL | Not covered (no cascade); `remove_event` or the repair command |
| Two calls race to create the same source's event | The unique constraint; the second raises `IntegrityError` (the publish fails and can be retried) |

## 8. Acceptance criteria

- [ ] A Django app can create, update and remove a calendar event for any of
      its objects with one call, without calendar UI.
- [ ] A Wagtail post with the mixin appears in its calendar when published,
      follows its edits when republished, and disappears when unpublished
      or deleted, with `sync_calendar_events` in cron for expiry and bulk
      unpublish.
- [ ] A synced event cannot be edited or deleted through the calendar; its
      summary links to the source and, for editors, to the source's editor.
- [ ] A members-only post gives a members-only event.
- [ ] All six tox environments pass.
