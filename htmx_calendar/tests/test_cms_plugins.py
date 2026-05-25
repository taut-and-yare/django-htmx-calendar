from unittest.mock import Mock
from unittest.mock import patch

import pytest

from htmx_calendar.cms_plugins import HAS_CMS

if not HAS_CMS:
    pytest.skip("django-cms not available", allow_module_level=True)

from django.contrib.admin import site as admin_site
from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError

from htmx_calendar.cms_plugins import CalendarPlugin
from htmx_calendar.cms_plugins import CalendarPluginModel
from htmx_calendar.models import Calendar


@pytest.mark.django_db
def test_calendar_plugin_model_clean_rejects_cross_site_calendar(site, calendar):
    """CalendarPluginModel.clean() raises ValidationError when calendar
    belongs to a different site than the CMS page."""
    other_site = Site.objects.create(domain="other.com", name="Other")
    calendar.site = other_site
    calendar.save(update_fields=["site"])

    fake_placeholder = Mock()
    fake_placeholder.page.site = site

    plugin = CalendarPluginModel()
    plugin.calendar = calendar
    plugin.calendar_id = calendar.pk
    plugin.placeholder_id = 1

    with patch.object(CalendarPluginModel, "placeholder", new_callable=lambda: property(lambda self: fake_placeholder)):
        with pytest.raises(ValidationError):
            plugin.clean()


@pytest.mark.django_db
def test_plugin_get_form_filters_calendar_queryset(site, calendar, rf, staff_user):
    """get_form() on the plugin class should filter calendars to request.site."""
    other_site = Site.objects.create(domain="other2.com", name="Other2")
    Calendar.objects.create(site=other_site, name="Other Cal", slug="other-cal")

    request = rf.get("/")
    request.site = site
    request.user = staff_user

    plugin_instance = CalendarPlugin(CalendarPluginModel, admin_site)
    FormClass = plugin_instance.get_form(request)
    qs = FormClass.base_fields["calendar"].queryset
    assert list(qs) == [calendar]
