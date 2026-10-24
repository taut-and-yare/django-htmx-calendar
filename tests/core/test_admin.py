import pytest
from django import forms
from django.contrib import admin
from django.contrib.auth.models import AnonymousUser

from htmx_calendar.admin import CalendarAdmin
from htmx_calendar.models import Calendar
from htmx_calendar.models import EventCategory


@pytest.fixture
def form_class(rf, settings):
    settings.CALENDAR_TEMPLATE_SETS = {"renaud": "Renaud"}
    request = rf.get("/")
    request.user = AnonymousUser()
    return CalendarAdmin(Calendar, admin.site).get_form(request)


def test_admin_offers_the_registered_template_sets(form_class):
    choices = list(form_class.base_fields["template_set"].choices)

    assert ("renaud", "Renaud") in choices


def test_admin_edits_views_as_checkboxes(form_class):
    field = form_class.base_fields["views"]

    assert isinstance(field.widget, forms.CheckboxSelectMultiple)
    assert [value for value, _label in field.choices] == [
        "monthly",
        "weekly",
        "daily",
        "yearly",
    ]


def test_admin_edits_label_sources_as_checkboxes(form_class):
    field = form_class.base_fields["label_providers"]

    assert isinstance(field.widget, forms.CheckboxSelectMultiple)
    assert "categories" in [value for value, _label in field.choices]


def test_admin_offers_the_label_displays(form_class):
    field = form_class.base_fields["label_display"]

    assert [value for value, _label in field.choices] == ["", "none", "legend", "filter"]


@pytest.mark.parametrize("name", ["template_set", "default_view", "label_display"])
def test_menus_offer_the_project_default_first(form_class, name):
    value, label = list(form_class.base_fields[name].choices)[0]

    assert (value, str(label)) == ("", "Project default")


@pytest.mark.parametrize("name", ["views", "label_providers"])
def test_checkbox_lists_explain_the_project_default(form_class, name):
    help_text = str(form_class.base_fields[name].help_text)

    assert help_text == "Tick none to use the project's default."


@pytest.mark.django_db
def test_admin_form_saves_the_options(form_class, site):
    form = form_class(
        data={
            "site": site.pk,
            "name": "Agenda",
            "slug": "agenda",
            "template_set": "renaud",
            "label_providers": ["categories"],
            "views": ["monthly", "daily"],
            "default_view": "daily",
            "label_display": "legend",
        },
    )
    assert form.is_valid(), form.errors

    calendar = form.save()
    calendar.refresh_from_db()

    assert calendar.template_set == "renaud"
    assert calendar.views == ["monthly", "daily"]
    assert calendar.default_view == "daily"
    assert calendar.label_display == "legend"


def test_admin_leaves_out_the_locked_options(rf, settings):
    settings.CALENDAR_EDITABLE_OPTIONS = ["label_display"]
    request = rf.get("/")
    request.user = AnonymousUser()

    fields = CalendarAdmin(Calendar, admin.site).get_form(request).base_fields

    assert "label_display" in fields
    for name in ["template_set", "views", "default_view", "label_providers"]:
        assert name not in fields


def test_categories_are_in_the_admin():
    model_admin = admin.site._registry[EventCategory]  # noqa: SLF001

    assert list(model_admin.list_display) == ["name", "calendar", "colour", "order"]
