import pytest

from calendrier.cms_plugins import HAS_CMS

if not HAS_CMS:
    pytest.skip("django-cms not available", allow_module_level=True)

from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError


@pytest.mark.django_db
def test_calendar_plugin_model_clean_rejects_cross_site_calendar(site, calendar):
    """CalendarPluginModel.clean() raises ValidationError when calendar
    belongs to a different site than the CMS page."""
    from calendrier.cms_plugins import CalendarPluginModel

    other_site = Site.objects.create(domain="other.com", name="Other")
    calendar.site = other_site
    calendar.save(update_fields=["site"])

    plugin = CalendarPluginModel()
    plugin.calendar = calendar
    plugin.calendar_id = calendar.pk

    class FakePage:
        site = site

    class FakePlaceholder:
        page = FakePage()

    plugin.placeholder = FakePlaceholder()
    plugin.placeholder_id = 1

    with pytest.raises(ValidationError):
        plugin.clean()


@pytest.mark.django_db
def test_plugin_get_form_filters_calendar_queryset(site, calendar, rf):
    """get_form() on the plugin class should filter calendars to request.site."""
    from calendrier.cms_plugins import CalendarPlugin
    from calendrier.models import Calendar

    other_site = Site.objects.create(domain="other2.com", name="Other2")
    Calendar.objects.create(site=other_site, name="Other Cal", slug="other-cal")

    request = rf.get("/")
    request.site = site

    plugin_instance = CalendarPlugin()
    FormClass = plugin_instance.get_form(request)
    qs = FormClass.base_fields["calendar"].queryset
    assert list(qs) == [calendar]
