import pytest
from django.contrib.auth.models import AnonymousUser
from django.template import Context
from django.template import Template

PRIVATE = "tests.core.policies.PrivatePolicy"


def _render(source, **context):
    return Template("{% load cal_tags %}" + source).render(Context(context))


@pytest.fixture
def page_request(rf, calendar):
    request = rf.get("/")
    request.user = AnonymousUser()
    request.site = calendar.site
    return request


@pytest.mark.django_db
def test_renders_the_default_view_inline(page_request, calendar):
    html = _render("{% render_calendar calendar %}", request=page_request, calendar=calendar)

    assert f'id="{calendar.slug}-monthly-grid"' in html


@pytest.mark.django_db
def test_renders_the_requested_view(page_request, calendar):
    html = _render(
        '{% render_calendar calendar view="weekly" %}',
        request=page_request,
        calendar=calendar,
    )

    assert f'id="{calendar.slug}-weekly-grid"' in html


@pytest.mark.django_db
def test_renders_the_requested_set_and_repeats_it(page_request, calendar, settings):
    settings.CALENDAR_TEMPLATE_SETS = {"testset": "Test set"}

    html = _render(
        '{% render_calendar calendar set="testset" %}',
        request=page_request,
        calendar=calendar,
    )

    assert "data-test-set-day" in html
    assert 'hx-vals="{&quot;set&quot;: &quot;testset&quot;}"' in html


@pytest.mark.django_db
def test_renders_nothing_without_view_permission(page_request, calendar, settings):
    settings.CALENDAR_POLICY = PRIVATE

    html = _render("{% render_calendar calendar %}", request=page_request, calendar=calendar)

    assert html.strip() == ""


@pytest.mark.django_db
def test_renders_nothing_for_a_view_not_offered(page_request, calendar):
    calendar.views = ["monthly"]
    calendar.save()

    html = _render(
        '{% render_calendar calendar view="weekly" %}',
        request=page_request,
        calendar=calendar,
    )

    assert html.strip() == ""


@pytest.mark.django_db
def test_renders_nothing_for_an_unknown_view(page_request, calendar):
    html = _render(
        '{% render_calendar calendar view="agenda" %}',
        request=page_request,
        calendar=calendar,
    )

    assert html.strip() == ""


@pytest.mark.django_db
def test_renders_nothing_without_a_request(calendar):
    assert _render("{% render_calendar calendar %}", calendar=calendar).strip() == ""


@pytest.mark.django_db
def test_unregistered_set_renders_the_package_grid(page_request, calendar):
    html = _render(
        '{% render_calendar calendar set="nope" %}',
        request=page_request,
        calendar=calendar,
    )

    assert f'id="{calendar.slug}-monthly-grid"' in html
    assert "hx-vals" not in html
