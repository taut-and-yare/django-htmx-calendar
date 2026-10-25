from unittest import mock

from django.template import Context
from django.template import Template
from django.template.loader import select_template

from htmx_calendar.options import CalendarOptions
from htmx_calendar.templating import template_names
from htmx_calendar.templating import template_path


def _options(template_set=""):
    return CalendarOptions(
        template_set=template_set,
        label_providers=("categories",),
        views=("monthly",),
        default_view="monthly",
        label_display="none",
        visible_start_hour=0,
        visible_end_hour=24,
    )


def _render(source, **context):
    return Template("{% load cal_tags %}" + source).render(Context(context)).strip()


def test_component_path():
    assert template_path("monthly_day") == "htmx_calendar/components/monthly_day.html"


def test_page_path():
    assert template_path("event_detail") == "htmx_calendar/event_detail.html"


def test_names_without_a_set():
    assert template_names("monthly_day") == [
        "htmx_calendar/components/monthly_day.html",
    ]


def test_names_with_a_set():
    assert template_names("monthly_day", "renaud") == [
        "htmx_calendar/sets/renaud/monthly_day.html",
        "htmx_calendar/components/monthly_day.html",
    ]


def test_cal_include_uses_the_package_template():
    html = _render('{% cal_include "view_label" mode="weekly" %}', cal_options=_options())

    assert html == "Week view"


def test_cal_include_prefers_the_set_template():
    html = _render(
        '{% cal_include "view_label" mode="weekly" %}',
        cal_options=_options("labelset"),
    )

    assert html == "Set view weekly"


def test_cal_include_falls_back_when_the_set_lacks_the_template():
    html = _render(
        '{% cal_include "view_label" mode="daily" %}',
        cal_options=_options("emptyset"),
    )

    assert html == "Day view"


def test_cal_include_without_options_uses_the_package_template():
    assert _render('{% cal_include "view_label" mode="monthly" %}') == "Month view"


def test_cal_include_arguments_do_not_leak_into_the_caller():
    html = _render('{% cal_include "view_label" mode="daily" %}[{{ mode }}]', mode="outer")

    assert html.endswith("[outer]")


def test_cal_include_looks_a_template_up_once_per_render():
    template = Template(
        "{% load cal_tags %}"
        '{% for m in modes %}{% cal_include "view_label" mode=m %}{% endfor %}',
    )

    with mock.patch(
        "htmx_calendar.templatetags.cal_tags.select_template",
        wraps=select_template,
    ) as spy:
        template.render(Context({"modes": ["daily", "weekly", "monthly"]}))

    assert spy.call_count == 1
