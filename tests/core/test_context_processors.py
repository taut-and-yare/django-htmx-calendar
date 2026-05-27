from htmx_calendar.context_processors import calendrier


def test_context_processor_returns_default_base_template(rf, settings):
    settings.CALENDRIER_BASE_TEMPLATE = "base.html"
    ctx = calendrier(rf.get("/"))
    assert ctx["calendrier_base_template"] == "base.html"


def test_context_processor_returns_configured_base_template(rf, settings):
    settings.CALENDRIER_BASE_TEMPLATE = "myapp/base.html"
    ctx = calendrier(rf.get("/"))
    assert ctx["calendrier_base_template"] == "myapp/base.html"
