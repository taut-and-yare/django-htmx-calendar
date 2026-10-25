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


def test_admin_offers_the_visible_hours(form_class):
    starts = list(form_class.base_fields["visible_start_hour"].choices)[1:]
    ends = list(form_class.base_fields["visible_end_hour"].choices)[1:]

    assert [value for value, _label in starts] == list(range(24))
    assert [value for value, _label in ends] == list(range(1, 25))
    assert (8, "08:00") in starts
    assert (24, "24:00") in ends


@pytest.mark.parametrize(
    "name",
    [
        "template_set",
        "default_view",
        "label_display",
        "visible_start_hour",
        "visible_end_hour",
    ],
)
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
            "visible_start_hour": "8",
            "visible_end_hour": "20",
        },
    )
    assert form.is_valid(), form.errors

    calendar = form.save()
    calendar.refresh_from_db()

    assert calendar.template_set == "renaud"
    assert calendar.views == ["monthly", "daily"]
    assert calendar.default_view == "daily"
    assert calendar.label_display == "legend"
    assert (calendar.visible_start_hour, calendar.visible_end_hour) == (8, 20)


@pytest.mark.django_db
def test_admin_form_leaves_the_hours_to_the_project(form_class, site):
    form = form_class(data={"site": site.pk, "name": "Agenda", "slug": "agenda"})
    assert form.is_valid(), form.errors

    calendar = form.save()
    calendar.refresh_from_db()

    assert (calendar.visible_start_hour, calendar.visible_end_hour) == (None, None)


@pytest.mark.django_db
@pytest.mark.parametrize(("start", "end"), [("20", "8"), ("8", "8")])
def test_admin_form_refuses_hours_that_make_no_day(form_class, site, start, end):
    form = form_class(
        data={
            "site": site.pk,
            "name": "Agenda",
            "slug": "agenda",
            "visible_start_hour": start,
            "visible_end_hour": end,
        },
    )

    assert not form.is_valid()
    assert "visible_end_hour" in form.errors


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
