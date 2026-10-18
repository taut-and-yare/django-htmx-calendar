from django import forms
from django.db import transaction
from django.forms import Media
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from recurrence import Recurrence
from recurrence.forms import RecurrenceField as RecurrenceFormField

from .labels import calendar_providers
from .models import Calendar
from .models import Event
from .models import EventInCalendar
from .permissions import audience_groups

EVENT_TYPE_ONE_OFF = "one_off"
EVENT_TYPE_RECURRENT = "recurrent"


class AddEventForm(forms.ModelForm):
    """Create or edit an Event and link it to a Calendar.

    - Event.site is derived from the provided calendar
    - Event.recurrences uses the submitted rules, or a single RDATE at dtstart
      when none are given (a one-off event)
    - The event is linked to the calendar via EventInCalendar
    - Label providers that offer a form field add it as ``labels_<provider name>``;
      saving calls the provider's ``save``
    - The audience: "Chosen groups" and its group checkboxes appear only when the
      policy's ``audience_groups`` offers a group; groups the form does not offer
      are kept, and a form posted without the field keeps the event's audience

    The form is laid out by ``htmx_calendar/components/event_form_fields.html``.
    """

    event_type = forms.ChoiceField(
        choices=[
            (EVENT_TYPE_ONE_OFF, _("One-off")),
            (EVENT_TYPE_RECURRENT, _("Recurrent")),
        ],
        initial=EVENT_TYPE_ONE_OFF,
        widget=forms.RadioSelect,
        required=True,
        label=_("Event type"),
    )
    dtstart = forms.DateTimeField(
        input_formats=[
            "%Y-%m-%dT%H:%M",  # for <input type="datetime-local">
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
        ],
        # <input type="datetime-local"> only accepts this exact format; any
        # other (including the locale's default) renders as an empty field.
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
    )
    # Optional: if left empty, we will default to a single RDATE at dtstart.
    recurrences = RecurrenceFormField(required=False)

    class Meta:
        model = Event
        fields = [
            "title",
            "dtstart",
            "recurrences",
            "duration",
            "unavailability",
            "location",
            "description",
            "photo",
            "audience",
        ]
        widgets = {"audience": forms.RadioSelect}

    @property
    def media(self):
        return Media(js=["/jsi18n/"]) + super().media

    def __init__(self, *args, calendar: Calendar, **kwargs):
        super().__init__(*args, **kwargs)
        self.calendar = calendar
        self.label_providers = {}
        for provider in calendar_providers(calendar):
            field = provider.form_field(calendar)
            if field is None:
                continue
            name = f"labels_{provider.name}"
            self.fields[name] = field
            self.label_providers[name] = provider
            if self.instance.pk is not None:
                self.initial[name] = provider.initial(calendar, self.instance)
        offered_groups = audience_groups(calendar)
        groups_offered = offered_groups.exists()
        self.fields["audience"].required = False
        self.fields["audience"].choices = [
            (value, label)
            for value, label in Event.Audience.choices
            if value != Event.Audience.GROUPS or groups_offered
        ]
        if groups_offered:
            self.fields["audience_groups"] = forms.ModelMultipleChoiceField(
                queryset=offered_groups,
                required=False,
                widget=forms.CheckboxSelectMultiple,
                label=_("Groups"),
            )
            if self.instance.pk is not None:
                self.initial["audience_groups"] = list(
                    self.instance.audience_groups.values_list("pk", flat=True),
                )

    @property
    def label_fields(self):
        """The label providers' bound fields, in provider order."""
        return [self[name] for name in self.label_providers]

    @property
    def audience_groups_field(self):
        """The bound group checkboxes, or None when no group is offered."""
        if "audience_groups" in self.fields:
            return self["audience_groups"]
        return None

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("audience") == Event.Audience.GROUPS:
            if (
                "audience_groups" not in self.errors
                and not cleaned_data.get("audience_groups")
                and not self._kept_groups()
            ):
                self.add_error("audience_groups", _("Choose at least one group."))
        return cleaned_data

    def _kept_groups(self):
        """The event's groups the form does not offer; saving keeps them."""
        if self.instance.pk is None or "audience_groups" not in self.fields:
            return []
        offered = self.fields["audience_groups"].queryset
        return list(self.instance.audience_groups.exclude(pk__in=offered))

    def clean_dtstart(self):
        dt = self.cleaned_data["dtstart"]
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt

    def save(self, commit=True, status=None, created_by=None):  # noqa: FBT002
        """Save the event and ensure its membership in the form's calendar.

        ``status`` only applies when the membership is created, and
        ``created_by`` only when the event is; editing keeps both.

        Label fields are saved only with ``commit=True``, and only for the
        fields the form template marked as shown with ``labels_shown`` (the
        package's template does), so an override that leaves them out keeps
        the labels. Everything is saved in one transaction.
        """
        instance = super().save(commit=False)
        if instance.pk is None and created_by is not None:
            instance.created_by = created_by

        # Required tenant/site
        instance.site = self.calendar.site

        # Recurrence rules: if none provided, default to a one-off RDATE at dtstart.
        dtstart = self.cleaned_data.get("dtstart")
        recurrences = self.cleaned_data.get("recurrences")

        if recurrences:
            instance.recurrences = recurrences
        elif dtstart is not None:
            instance.recurrences = Recurrence(rdates=[dtstart])

        if commit:
            shown = self._shown_label_fields()
            with transaction.atomic():
                instance.save()
                EventInCalendar.objects.get_or_create(
                    event=instance,
                    calendar=self.calendar,
                    defaults={"status": status} if status else {},
                )
                if self.cleaned_data.get("audience") == Event.Audience.GROUPS:
                    instance.audience_groups.set(
                        [*self._kept_groups(), *self.cleaned_data["audience_groups"]],
                    )
                for name, provider in self.label_providers.items():
                    if name in shown:
                        provider.save(self.calendar, instance, self.cleaned_data.get(name))

        return instance

    def _shown_label_fields(self):
        """The label field names the submitted form said it displayed."""
        if hasattr(self.data, "getlist"):
            return set(self.data.getlist("labels_shown"))
        shown = self.data.get("labels_shown", [])
        return {shown} if isinstance(shown, str) else set(shown)
