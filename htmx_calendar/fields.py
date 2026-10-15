from django import forms
from django.db import models
from django.utils.text import capfirst


class ChoiceListField(models.JSONField):
    """A JSON list of names, edited as checkboxes.

    ``choices_source`` is a callable returning ``(value, label)`` pairs. It is
    called when a form is built, so the choices follow the settings without
    a migration.
    """

    def __init__(self, *args, choices_source=None, **kwargs):
        self.choices_source = choices_source
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["choices_source"] = self.choices_source
        return name, path, args, kwargs

    def formfield(self, **kwargs):  # noqa: ARG002
        return forms.MultipleChoiceField(
            choices=self.choices_source,
            widget=forms.CheckboxSelectMultiple,
            required=not self.blank,
            label=capfirst(self.verbose_name),
            help_text=self.help_text,
        )
