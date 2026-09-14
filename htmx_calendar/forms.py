from crispy_forms.helper import FormHelper
from crispy_forms.layout import HTML
from crispy_forms.layout import Fieldset
from crispy_forms.layout import Layout
from django import forms
from django.forms import Media
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from recurrence import Recurrence
from recurrence.forms import RecurrenceField as RecurrenceFormField

from .models import Calendar
from .models import Event
from .models import EventInCalendar

EVENT_TYPE_ONE_OFF = "one_off"
EVENT_TYPE_RECURRENT = "recurrent"


class AddEventForm(forms.ModelForm):
    """Create or edit an Event and link it to a Calendar.

    - Event.site is derived from the provided calendar
    - Event.recurrences uses the submitted rules, or a single RDATE at dtstart
      when none are given (a one-off event)
    - The event is linked to the calendar via EventInCalendar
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
        ]

    @property
    def media(self):
        return Media(js=["/jsi18n/"]) + super().media

    def __init__(self, *args, calendar: Calendar, **kwargs):
        super().__init__(*args, **kwargs)
        self.calendar = calendar
        self.helper = FormHelper(self)
        self.helper.form_tag = False
        self.helper.include_media = False
        initial_duration = self.instance.duration if self.instance.pk else 0
        duration_label = _("Duration")
        minutes_label = _("minutes")
        hours_label = _("hours")
        days_label = _("days")
        self.helper.layout = Layout(
            Fieldset(
                "",
                "unavailability",
                "event_type",
                HTML('<div data-cal-hide-if-unavail>'),
                "title",
                HTML("</div>"),
                "dtstart",
                HTML('<div data-cal-show-if-recurrent style="display:none">'),
                "recurrences",
                HTML("</div>"),
                HTML(f"""
                <div data-cal-duration class="mb-3">
                  <label class="block text-gray-700 text-sm font-bold mb-2">
                    {duration_label}<span class="asteriskField">*</span></label>
                  <div class="flex gap-2">
                    <input type="number" min="1" data-cal-duration-val value="{initial_duration}"
                      class="w-24 border border-gray-300 rounded px-2 py-1 text-sm">
                    <select data-cal-duration-unit
                            class="border border-gray-300 rounded px-2 py-1 text-sm">
                      <option value="1">{minutes_label}</option>
                      <option value="60">{hours_label}</option>
                      <option value="1440">{days_label}</option>
                    </select>
                    <input type="hidden" name="duration" value="{initial_duration}">
                  </div>
                </div>
                """),
                HTML('<div data-cal-hide-if-unavail>'),
                "location",
                "description",
                "photo",
                HTML("</div>"),
            ),
        )

    def clean_dtstart(self):
        dt = self.cleaned_data["dtstart"]
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt

    def save(self, commit=True, status=None):  # noqa: FBT002
        """Save the event and ensure its membership in the form's calendar.

        ``status`` only applies when the membership is created; editing an
        event keeps its existing status.
        """
        instance = super().save(commit=False)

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
            instance.save()
            EventInCalendar.objects.get_or_create(
                event=instance,
                calendar=self.calendar,
                defaults={"status": status} if status else {},
            )

        return instance
