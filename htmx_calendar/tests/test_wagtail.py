import pytest

# Try to import wagtail; skip entire test module if unavailable or misconfigured
try:
    import wagtail  # noqa: F401
except ImportError:
    pytest.skip("wagtail not installed", allow_module_level=True)
except RuntimeError:
    # Wagtail may raise RuntimeError if not properly configured (e.g., not in INSTALLED_APPS)
    pytest.skip("wagtail not properly configured", allow_module_level=True)

from django.contrib.sites.models import Site
from htmx_calendar.models import Calendar


@pytest.mark.django_db
def test_snippet_viewset_get_queryset_filters_by_site(site, calendar, rf):
    """CalendarSnippetViewSet.get_queryset() returns only calendars for request.site."""
    try:
        from htmx_calendar.wagtail_hooks import CalendarSnippetViewSet
    except (RuntimeError, ImportError):
        pytest.skip("wagtail not properly configured or CalendarSnippetViewSet not available")

    other_site = Site.objects.create(domain="wagtail-other.com", name="WagtailOther")
    Calendar.objects.create(site=other_site, name="Other Cal", slug="other-cal")

    request = rf.get("/")
    request.site = site

    viewset = CalendarSnippetViewSet()
    qs = viewset.get_queryset(request)
    assert list(qs) == [calendar]


@pytest.mark.django_db
def test_calendar_chooser_block_init():
    """CalendarChooserBlock can be instantiated."""
    try:
        from htmx_calendar.wagtail_blocks import CalendarChooserBlock
    except RuntimeError:
        pytest.skip("wagtail not properly configured")

    block = CalendarChooserBlock()
    assert block is not None
