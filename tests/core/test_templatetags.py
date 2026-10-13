import pytest
from django.contrib.auth.models import AnonymousUser
from django.template import Context
from django.template import Template

CAN_ADD_TEMPLATE = (
    '{% load cal_tags %}{% calendar_can calendar "add_event" as can_add %}{{ can_add }}'
)


def _render(context):
    return Template(CAN_ADD_TEMPLATE).render(Context(context))


def _render_for(rf, user, calendar):
    request = rf.get("/")
    request.user = user
    return _render({"request": request, "calendar": calendar})


@pytest.mark.django_db
def test_calendar_can_is_true_for_staff(rf, calendar, staff_user):
    assert _render_for(rf, staff_user, calendar) == "True"


@pytest.mark.django_db
def test_calendar_can_is_false_for_non_staff(rf, calendar, regular_user):
    assert _render_for(rf, regular_user, calendar) == "False"


@pytest.mark.django_db
def test_calendar_can_is_false_for_anonymous(rf, calendar):
    assert _render_for(rf, AnonymousUser(), calendar) == "False"


@pytest.mark.django_db
def test_calendar_can_is_false_without_request(calendar):
    assert _render({"calendar": calendar}) == "False"
