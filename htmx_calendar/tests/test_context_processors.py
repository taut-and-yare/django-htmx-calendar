import pytest
from django.test import RequestFactory, override_settings


def test_context_processor_returns_default_base_template():
    from htmx_calendar.context_processors import calendrier

    rf = RequestFactory()
    request = rf.get("/")
    with override_settings(CALENDRIER_BASE_TEMPLATE="base.html"):
        ctx = calendrier(request)
    assert ctx["calendrier_base_template"] == "base.html"


def test_context_processor_returns_configured_base_template():
    from htmx_calendar.context_processors import calendrier

    rf = RequestFactory()
    request = rf.get("/")
    with override_settings(CALENDRIER_BASE_TEMPLATE="myapp/base.html"):
        ctx = calendrier(request)
    assert ctx["calendrier_base_template"] == "myapp/base.html"
