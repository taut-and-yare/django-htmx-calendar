import pytest
from django.contrib.auth.models import AnonymousUser
from django.template import Context
from django.template import Template
from django.test import RequestFactory

CAN_ADD_TEMPLATE = (
    '{% load cal_tags %}{% calendar_can calendar "add_event" as can_add %}{{ can_add }}'
)


def _render(context):
    return Template(CAN_ADD_TEMPLATE).render(Context(context))


def _render_for(user, calendar):
    request = RequestFactory().get("/")
    request.user = user
    return _render({"request": request, "calendar": calendar})


@pytest.mark.django_db
def test_calendar_can_is_true_for_staff(calendar, staff_user):
    assert _render_for(staff_user, calendar) == "True"


@pytest.mark.django_db
def test_calendar_can_is_false_for_non_staff(calendar, regular_user):
    assert _render_for(regular_user, calendar) == "False"


@pytest.mark.django_db
def test_calendar_can_is_false_for_anonymous(calendar):
    assert _render_for(AnonymousUser(), calendar) == "False"


@pytest.mark.django_db
def test_calendar_can_is_false_without_request(calendar):
    assert _render({"calendar": calendar}) == "False"
