# Event visibility: who may see each event

**Date:** 2026-10-17
**Status:** Approved in conversation, awaiting owner review of this document
**Builds on:** `2026-10-15-extension-points-design.md` (the permission policy, section 4.4; labels, section 4.3), merged on `main`

## 1. Purpose

A calendar must be able to mix public events with events only some people
may see, for example a naturalists' association whose outings are public but
whose board meetings are for its members. Today viewing is decided per
calendar (`can(user, "view", calendar)`) and per publication status
(`visible_statuses`); nothing is decided per event.

The package stays generic. By default an event is exactly as visible as its
calendar; an event can be given an audience of its own (logged-in users, or
chosen groups), which narrows that visibility. This covers most sites with no
code, and one policy method lets a site apply any other rule.

## 2. Decisions

| # | Decision | Reason |
|---|---|---|
| 1 | The audience lives on `Event`, not on its membership in a calendar | A restriction travels with the event: adding an event with an audience of its own to another calendar cannot widen it |
| 2 | By default an event is as visible as its calendar; its own audience (logged-in users, or chosen groups) can only narrow that | Every grid and the summary already check the calendar's `view` first, so an event can never be seen by someone who may not view its calendar; a "public" choice could not widen anything and would mislead on a private calendar |
| 3 | Outside the audience, an event leaves no trace | No placeholder rendering path; a members-only event reveals nothing |
| 4 | One policy method, `visible_memberships`, decides visibility, on a queryset | One place for the rule; filtering in SQL keeps "+N more" and the week and day lanes right |
| 5 | The policy also says which groups the form offers (`audience_groups`) | Django groups are shared by every site of a project (multi_site) |
| 6 | The legend lists only labels carried by an event the visitor can see, in any period | Hidden events must not show through their categories; a period-based legend would drop the selection on navigation |
| 7 | The audience field is on every calendar's event form | One field defaulting to "Same as the calendar"; hiding it waits until a site asks |

## 3. Design

### 3.1 Data model

`Event` gains:

- `audience`: char, blank, choices `""` ("Same as the calendar", the
  default), `authenticated` ("Logged-in users"), `groups` ("Chosen groups").
- `audience_groups`: many-to-many to `auth.Group`, blank; read only when
  `audience` is `groups`.

One migration; existing events get `""`, so nothing changes for them.

### 3.2 Meaning

- Nobody sees an event without being allowed to view its calendar
  (`can(user, "view", calendar)`, checked by every grid and the summary, as
  today). Within that, a visitor sees an event only if both its publication
  status (as today) and its audience allow it.
- `""` (no audience of its own): everyone who may view the calendar. An event
  in several calendars follows each one.
- `authenticated`: logged-in users who may view the calendar. `groups`:
  logged-in users, in at least one of `audience_groups`, who may view the
  calendar. An event's own audience therefore only ever narrows its
  calendar's visibility.
- Users who may edit the calendar (`can(user, "edit_event", calendar)`) see
  every event, whatever its audience, as they already see every status.
- A `groups` event with no group is visible only to editors (the form refuses
  to save it that way, 3.5).
- Outside the audience, the event is absent from the grids, the month cells'
  "+N more" counts, the week and day lanes, the label filter's results and
  the legend (3.4); its summary and edit URLs answer 404.

### 3.3 Policy

`CalendarPolicy` (in `htmx_calendar.policy`) gains two methods with defaults,
so existing policies keep working:

```python
def visible_memberships(self, user, calendar, memberships) -> QuerySet:
    """Narrow ``memberships`` (EventInCalendar rows of ``calendar``) to those
    ``user`` may see."""

def audience_groups(self, calendar) -> QuerySet[Group]:
    """The groups the event form may offer for ``calendar``."""
```

- The default `visible_memberships` keeps memberships whose status is in
  `self.visible_statuses(user, calendar)`; unless
  `self.can(user, "edit_event", calendar)`, it then applies the audience rule
  of 3.2. It filters in the database (no per-event Python loop) and returns
  each membership once.
- The default `audience_groups` returns all groups.
- `htmx_calendar.permissions` gains `visible_memberships(user, calendar,
  memberships)`, delegating to the configured policy, beside `can` and
  `visible_statuses`.

### 3.4 Enforcement points

- **Grids, their HTMX fragments and `{% render_calendar %}`:** the grid
  context computes `visible_memberships(request.user, calendar,
  calendar.event_memberships.all())` and passes it to the services, which
  expand only those memberships. The four `get_*_context` builders and
  `occurrences_for_calendar_between` take these memberships in place of the
  `statuses` / `include_statuses` they take today. Called without them (as
  the frozen django CMS plugin does), they show only published events
  without an audience of their own: the safe default for a caller that knows
  no user.
- **Label filtering** narrows within the visible memberships, as it now
  narrows within the statuses.
- **Legend:** `cal_label_groups` lists only labels carried by at least one
  visible event of the calendar, in any period (one `labels_for_events` call
  per provider over the visible events). The same rule hides categories no
  event uses. `cal_selected_labels` keeps only keys the legend shows.
- **Event summary and edit form:** answer 404 when the event's membership is
  not among the user's visible memberships (they check the status only today).
- **Delete:** unchanged (the delete permission); a user who may delete is an
  editor and sees every event.

### 3.5 Editing

- **Event form:** a field "Who can see this event" (radio: Same as the
  calendar, Logged-in users, and Chosen groups only when
  `audience_groups(calendar)` is not empty); with "Chosen groups", checkboxes
  of `audience_groups(calendar)`, shown and hidden by the form script as the
  recurrence fields are.
  - "Chosen groups" requires at least one group; a group outside
    `audience_groups(calendar)` is refused.
  - Groups the event already has that the form does not offer (set in the
    admin, or offered on another calendar) are kept on save.
  - A form template that leaves the field out keeps the event's audience
    ("Same as the calendar" for a new event), like the label fields'
    `labels_shown` guard.
- **Django admin:** `EventAdmin` shows `audience` and `audience_groups`.
- **Wagtail:** nothing (Event is not a snippet; the host API spec may change
  that).

### 3.6 Rendering

- For editors, event elements of events with an audience of their own carry
  `data-cal-audience="authenticated"` or `data-cal-audience="groups"`, beside
  `data-cal-status`; the package stylesheet gives them a light marker.
- The event summary shows editors "Visible to: logged-in users" or "Visible
  to: <group names>".
- New strings get French translations.

## 4. Tests

- Outsiders do not see restricted events in any of the four grids, the
  month cells' "+N more", the week and day lanes, the summary (404), the edit
  form (404) and `{% render_calendar %}`.
- Events without an audience of their own are seen by everyone who may view
  the calendar, exactly as before; an event in a public and a private
  calendar follows each.
- Logged-in users see `authenticated` events; group members see their
  groups' events; others do not; editors see all, marked with
  `data-cal-audience`.
- An event's own audience never widens its calendar: on a calendar the user
  may not view, nothing is shown, whatever the event's audience.
- A pending restricted event stays hidden from its audience until published.
- The legend omits labels whose only events are hidden, and categories no
  event uses; a selected key the legend does not show is dropped.
- A host policy overriding `visible_memberships` changes what grids and the
  summary show; `audience_groups` limits what the form offers and accepts.
- The form saves the audience and groups; refuses "Chosen groups" without a
  group; keeps groups it does not offer; a form template without the field
  keeps the audience.
- Without visible memberships, the services show only published events
  without an audience of their own.
- The query count of a grid render stays constant as events grow.
- All on the six tox environments.

## 5. Docs

- README, permissions section: audiences, `visible_memberships`,
  `audience_groups`, and an example policy limiting groups to the site's own.
- CHANGELOG: Added (audiences, the two policy methods, the legend rule);
  Breaking (the grid builders and `occurrences_for_calendar_between` take
  visible memberships instead of statuses; the legend omits unused labels);
  Upgrading (multi_site): override `audience_groups` in the site policies if
  the sites use groups.

## 6. Out of scope

- The host API (a blog post as an event): the next spec.
- Per-calendar audiences (decision 1).
- Placeholders for hidden events (decision 3).
- Hiding the audience field per site (decision 7).

## 7. Risks

| Risk | Handling |
|---|---|
| A host policy overrides `visible_statuses` only | The default `visible_memberships` calls it, so the override still applies |
| Group joins duplicate memberships | The default filters through a subquery and returns each membership once; covered by a test |
| A host's own template set copies a grid and reads `statuses` | The CHANGELOG's Breaking line names the builders' new argument |
| An event with an audience of its own is linked into a second calendar | The audience is on the event (decision 1), so it stays restricted there |
| An event without an audience of its own, in a private calendar, is linked into a public one | It becomes visible there, by design: it is as visible as each of its calendars; the form's default label ("Same as the calendar") says so |

## 8. Acceptance criteria

- [ ] With no new configuration, every calendar behaves as before, except that
      the legend omits labels no visible event uses.
- [ ] An event is as visible as its calendar unless it has an audience of its
      own (logged-in users, or chosen groups), set from the event form or the
      admin, which narrows it.
- [ ] Outside its audience, an event cannot be seen through any grid, count,
      legend, summary, edit URL or embed.
- [ ] A host policy can replace the rule and limit the groups offered.
- [ ] All six tox environments pass.
