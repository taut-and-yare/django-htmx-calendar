from htmx_calendar.context_processors import calendar as calendar_processor


def test_context_processor_defaults_to_base_html(rf, settings):
    settings.CALENDAR_BASE_TEMPLATE = "base.html"

    ctx = calendar_processor(rf.get("/"))

    assert ctx["calendar_base_template"] == "base.html"


def test_context_processor_reads_calendar_base_template(rf, settings):
    settings.CALENDAR_BASE_TEMPLATE = "myapp/base.html"

    ctx = calendar_processor(rf.get("/"))

    assert ctx["calendar_base_template"] == "myapp/base.html"
