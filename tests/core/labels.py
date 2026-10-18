"""Label providers defined outside the package, for the tests."""

from django import forms
from django.db.models import Q

from htmx_calendar.labels import Label
from htmx_calendar.labels import LabelProvider


class InitialProvider(LabelProvider):
    """Labels each event with the first letter of its title; "A" is green."""

    verbose_name = "Initials"

    def label(self, letter):
        return Label(
            key=f"initial:{letter}",
            name=letter,
            colour="#00aa00" if letter == "A" else None,
            group="Initial",
        )

    def labels(self, calendar):
        titles = calendar.event_memberships.values_list("event__title", flat=True)
        letters = sorted({title[:1].upper() for title in titles if title})
        return [self.label(letter) for letter in letters]

    def labels_for_events(self, calendar, event_ids):
        rows = calendar.event_memberships.filter(event_id__in=event_ids).values_list(
            "event_id",
            "event__title",
        )
        return {
            event_id: [self.label(title[:1].upper())]
            for event_id, title in rows
            if title
        }

    def filter_events(self, calendar, events, keys):
        query = Q()
        for key in keys:
            query |= Q(title__istartswith=key.removeprefix("initial:"))
        return events.filter(query)


class IteratingProvider(InitialProvider):
    """Iterates event_ids instead of only using them in a lookup."""

    def labels_for_events(self, calendar, event_ids):
        ids = [int(event_id) for event_id in event_ids]
        return super().labels_for_events(calendar, ids)


class UnsafeColourProvider(InitialProvider):
    """Returns a colour that is not #rrggbb."""

    def label(self, letter):
        return Label(
            key=f"initial:{letter}",
            name=letter,
            colour="red; background: url(https://example.com/x)",
            group="Initial",
        )


class NoteProvider(LabelProvider):
    """Edits a free-text note in the event form and records what it saves."""

    verbose_name = "Notes"
    saved = []  # noqa: RUF012

    def labels(self, calendar):
        return []

    def labels_for_events(self, calendar, event_ids):
        return {}

    def filter_events(self, calendar, events, keys):
        return events

    def form_field(self, calendar):
        return forms.CharField(required=False, label="Note")

    def initial(self, calendar, event):
        return "initial note"

    def save(self, calendar, event, value):
        NoteProvider.saved.append((calendar.pk, event.pk, value))


class FailingProvider(LabelProvider):
    """Offers a form field whose save always fails."""

    verbose_name = "Failing"

    def labels(self, calendar):
        return []

    def labels_for_events(self, calendar, event_ids):
        return {}

    def filter_events(self, calendar, events, keys):
        return events

    def form_field(self, calendar):
        return forms.CharField(required=False, label="Failing")

    def save(self, calendar, event, value):
        msg = "provider failed"
        raise RuntimeError(msg)
