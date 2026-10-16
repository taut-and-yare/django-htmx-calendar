import pytest
from django import forms
from django.contrib.sites.models import Site
from wagtail import hooks
from wagtail.admin.panels import ObjectList

from htmx_calendar.models import Calendar
from htmx_calendar.wagtail_blocks import CalendarChooserBlock
from htmx_calendar.wagtail_hooks import CalendarSnippetViewSet


@pytest.mark.django_db
def test_snippet_viewset_get_queryset_filters_by_site(site, calendar, rf):
    other_site = Site.objects.create(domain="wagtail-other.com", name="WagtailOther")
    Calendar.objects.create(site=other_site, name="Other Cal", slug="other-cal")

    request = rf.get("/")
    request.site = site

    viewset = CalendarSnippetViewSet()
    qs = viewset.get_queryset(request)
    assert list(qs) == [calendar]


@pytest.mark.django_db
def test_calendar_chooser_block_init():
    block = CalendarChooserBlock()
    assert block is not None


def test_snippet_form_offers_the_calendar_options(settings):
    settings.CALENDAR_TEMPLATE_SETS = {"renaud": "Renaud"}

    edit_handler = ObjectList(CalendarSnippetViewSet.panels).bind_to_model(Calendar)
    fields = edit_handler.get_form_class().base_fields

    assert ("renaud", "Renaud") in list(fields["template_set"].choices)
    assert isinstance(fields["views"].widget, forms.CheckboxSelectMultiple)
    assert isinstance(fields["label_providers"].widget, forms.CheckboxSelectMultiple)
    assert "default_view" in fields


@pytest.mark.django_db
def test_group_permissions_screen_lists_the_event_permissions():
    codenames = set()
    for hook in hooks.get_hooks("register_permissions"):
        codenames.update(hook().values_list("codename", flat=True))

    assert {
        "add_event",
        "change_event",
        "delete_event",
        "publish_event",
    } <= codenames
