"""Labels: the categories, tags or any other marks a site puts on events.

The package colours, lists and filters labels; where they come from is up to
the providers registered in ``CALENDAR_LABEL_PROVIDERS``. The built-in
``categories`` provider wraps ``EventCategory``.
"""

import re
from dataclasses import dataclass

from django import forms
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from .models import EventCategory
from .models import EventInCalendar
from .models import EventInCalendarCategory
from .options import calendar_options
from .options import import_from_setting
from .options import registered_label_providers

COLOUR = re.compile(r"#[0-9a-fA-F]{6}")


@dataclass(frozen=True)
class Label:
    """One label of a calendar.

    ``key`` is unique within the calendar (e.g. ``"category:concert"``),
    ``colour`` is ``"#rrggbb"`` or None, ``group`` is the legend heading.
    """

    key: str
    name: str
    colour: str | None
    group: str

    @property
    def css_colour(self):
        """The colour if it is a valid ``#rrggbb``, else None."""
        if self.colour and COLOUR.fullmatch(self.colour):
            return self.colour
        return None


class LabelProvider:
    """Supplies the labels of a calendar.

    Subclass it and register the subclass in ``CALENDAR_LABEL_PROVIDERS``;
    the registry name is set on each instance as ``name``.
    ``labels_for_events`` must answer in a bounded number of queries,
    whatever the number of events. ``filter_events`` narrows a queryset of
    ``Event`` to those carrying any of ``keys`` that belong to this provider.
    ``form_field``, ``initial`` and ``save`` are optional: they let editors
    set the labels in the event form.
    """

    name = ""
    verbose_name = ""

    def labels(self, calendar):
        raise NotImplementedError

    def labels_for_events(self, calendar, event_ids):
        """Return ``{event_id: [Label, ...]}`` for the given events.

        ``event_ids`` is an iterable of event ids, possibly a queryset.
        """
        raise NotImplementedError

    def filter_events(self, calendar, events, keys):
        raise NotImplementedError

    def form_field(self, calendar):  # noqa: ARG002
        return None

    def initial(self, calendar, event):  # noqa: ARG002
        return None

    def save(self, calendar, event, value):  # noqa: ARG002
        pass


class _CategoryChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return obj.name


class CategoryProvider(LabelProvider):
    """The calendar's ``EventCategory`` rows, as labels ``category:<slug>``."""

    verbose_name = _("Categories")
    prefix = "category:"

    def _label(self, category):
        return Label(
            key=f"{self.prefix}{category.slug}",
            name=category.name,
            colour=category.colour or None,
            group=gettext("Category"),
        )

    def _categories(self, calendar):
        return EventCategory.objects.filter(calendar=calendar)

    def labels(self, calendar):
        return [self._label(category) for category in self._categories(calendar)]

    def labels_for_events(self, calendar, event_ids):
        links = (
            EventInCalendarCategory.objects.filter(
                membership__calendar=calendar,
                membership__event_id__in=event_ids,
            )
            .select_related("category", "membership")
            .order_by("category__order", "category__name")
        )
        found = {}
        for link in links:
            found.setdefault(link.membership.event_id, []).append(self._label(link.category))
        return found

    def filter_events(self, calendar, events, keys):
        slugs = [key.removeprefix(self.prefix) for key in keys if key.startswith(self.prefix)]
        return events.filter(
            calendar_memberships__calendar=calendar,
            calendar_memberships__categories__slug__in=slugs,
        ).distinct()

    def form_field(self, calendar):
        categories = self._categories(calendar)
        if not categories.exists():
            return None
        return _CategoryChoiceField(
            queryset=categories,
            required=False,
            widget=forms.CheckboxSelectMultiple,
            label=_("Categories"),
        )

    def initial(self, calendar, event):
        return list(
            self._categories(calendar)
            .filter(memberships__event=event)
            .values_list("pk", flat=True),
        )

    def save(self, calendar, event, value):
        membership = EventInCalendar.objects.get(event=event, calendar=calendar)
        membership.categories.set(value)


def get_provider(name):
    """Return a provider instance registered as ``name``, or None.

    Providers are cheap to create, so each call makes a new one: there is no
    cache to keep in step with the settings.
    """
    path = registered_label_providers().get(name)
    if path is None:
        return None
    provider = import_from_setting(path)()
    provider.name = name
    return provider


def calendar_providers(calendar, options=None):
    """Return the providers ``calendar`` uses, in order."""
    options = options or calendar_options(calendar)
    providers = (get_provider(name) for name in options.label_providers)
    return [provider for provider in providers if provider is not None]


def calendar_labels(calendar, providers):
    """Return every label the providers offer for ``calendar``, in order."""
    return [label for provider in providers for label in provider.labels(calendar)]


def used_labels(calendar, providers, event_ids):
    """Return the labels at least one of ``event_ids`` carries, in provider order."""
    used = {
        label.key
        for labels in labels_by_event(calendar, providers, event_ids).values()
        for label in labels
    }
    return [
        label for label in calendar_labels(calendar, providers) if label.key in used
    ]


def group_labels(labels):
    """Return ``[(group, [label, …]), …]``, groups in order of first appearance."""
    groups = {}
    for label in labels:
        groups.setdefault(label.group, []).append(label)
    return list(groups.items())


def labels_by_event(calendar, providers, event_ids):
    """Return ``{event_id: (label, …)}``, one ``labels_for_events`` call per provider."""
    found = {}
    for provider in providers:
        for event_id, labels in provider.labels_for_events(calendar, event_ids).items():
            found.setdefault(event_id, []).extend(labels)
    return {event_id: tuple(labels) for event_id, labels in found.items()}


def narrow_events(calendar, providers, keys, events):
    """Narrow ``events`` (a queryset of ``Event``) to those matching ``keys``.

    Keys are grouped by their label's group: OR within a group, AND across
    groups. Keys no provider offers are ignored; when none is left,
    ``events`` is returned unchanged.
    """
    selected = set(keys)
    groups = {}
    for provider in providers:
        for label in provider.labels(calendar):
            if label.key in selected:
                groups.setdefault(label.group, {}).setdefault(provider, []).append(label.key)
    for keys_by_provider in groups.values():
        matching = set()
        for provider, provider_keys in keys_by_provider.items():
            found = provider.filter_events(calendar, events, provider_keys)
            matching.update(found.values_list("pk", flat=True))
        events = events.filter(pk__in=matching)
    return events
