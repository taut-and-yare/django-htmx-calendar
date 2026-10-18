from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import CommandError
from django.core.management import call_command
from django.utils import timezone
from wagtail.actions.publish_page_revision import PublishPageRevisionAction
from wagtail.actions.unpublish_page import UnpublishPageAction
from wagtail.models import Page
from wagtail.models import PageViewRestriction

from htmx_calendar.api import event_for
from htmx_calendar.models import Event
from htmx_calendar.models import EventInCalendar
from htmx_calendar.wagtail_mixins import MAX_DURATION
from tests.core.helpers import event_url
from tests.wagtailapp.models import BlogPage


@pytest.fixture
def home(db):
    return Page.objects.get(depth=2)


@pytest.fixture
def start():
    return timezone.now().replace(microsecond=0) + timedelta(days=3)


def _draft(parent, calendar, start, slug="fair", **kwargs):
    post = BlogPage(
        title="Fair",
        slug=slug,
        live=False,
        event_calendar=calendar,
        event_start=start,
        event_location="Square",
        **kwargs,
    )
    parent.add_child(instance=post)
    return post


def _published(parent, calendar, start, **kwargs):
    post = _draft(parent, calendar, start, **kwargs)
    post.save_revision().publish()
    return BlogPage.objects.get(pk=post.pk)


@pytest.mark.django_db
def test_a_draft_is_not_in_the_calendar(home, calendar, start):
    post = _draft(home, calendar, start)

    assert event_for(post) is None


@pytest.mark.django_db
def test_publishing_creates_the_event(home, calendar, start):
    post = _published(home, calendar, start)

    event = event_for(post)
    assert (event.title, event.dtstart, event.location) == ("Fair", start, "Square")
    assert event.duration == 60
    assert event.show_time is True
    assert event.audience == ""
    membership = EventInCalendar.objects.get(event=event)
    assert membership.calendar == calendar
    assert membership.status == EventInCalendar.Status.PUBLISHED


@pytest.mark.django_db
def test_the_admin_publish_action_creates_the_event(home, calendar, start):
    post = _draft(home, calendar, start)

    PublishPageRevisionAction(post.save_revision()).execute(skip_permission_checks=True)

    assert event_for(post) is not None


@pytest.mark.django_db
def test_the_end_gives_the_duration(home, calendar, start):
    post = _published(home, calendar, start, event_end=start + timedelta(minutes=150))

    assert event_for(post).duration == 150


@pytest.mark.django_db
def test_saving_a_draft_does_not_change_the_event(home, calendar, start):
    post = _published(home, calendar, start)
    post.title = "Changed"

    post.save_revision()

    assert event_for(post).title == "Fair"


@pytest.mark.django_db
def test_republishing_updates_the_event(home, calendar, start):
    post = _published(home, calendar, start)
    first = event_for(post)
    post.title = "Village fair"

    post.save_revision().publish()

    event = event_for(post)
    assert event.pk == first.pk
    assert event.title == "Village fair"


@pytest.mark.django_db
def test_clearing_the_event_fields_removes_the_event(home, calendar, start):
    post = _published(home, calendar, start)
    post.event_calendar = None
    post.event_start = None

    post.save_revision().publish()

    assert event_for(post) is None


@pytest.mark.django_db
def test_the_admin_unpublish_action_removes_the_event(home, calendar, start):
    post = _published(home, calendar, start)

    UnpublishPageAction(post).execute(skip_permission_checks=True)

    assert event_for(post) is None


@pytest.mark.django_db
def test_unpublishing_a_parent_with_its_children_removes_the_event(
    home,
    calendar,
    start,
    admin_user,
):
    index = Page(title="Blog", slug="blog")
    home.add_child(instance=index)
    post = _published(index, calendar, start)

    UnpublishPageAction(index, user=admin_user, include_descendants=True).execute(
        skip_permission_checks=True,
    )

    assert event_for(post) is None


@pytest.mark.django_db
def test_deleting_the_page_removes_the_event(home, calendar, start):
    post = _published(home, calendar, start)

    post.delete()

    assert not Event.objects.exists()


@pytest.mark.django_db
def test_deleting_the_parent_removes_the_event(home, calendar, start):
    index = Page(title="Blog", slug="blog")
    home.add_child(instance=index)
    _published(index, calendar, start)

    index.delete()

    assert not Event.objects.exists()


@pytest.mark.django_db
def test_scheduled_publishing_syncs(home, calendar, start):
    post = _draft(home, calendar, start)
    post.save_revision(approved_go_live_at=timezone.now() - timedelta(minutes=1))

    call_command("publish_scheduled")

    assert event_for(post) is not None


@pytest.mark.django_db
def test_a_login_restricted_page_gives_a_logged_in_event(home, calendar, start):
    post = _draft(home, calendar, start)
    PageViewRestriction.objects.create(page=post, restriction_type=PageViewRestriction.LOGIN)

    post.save_revision().publish()

    assert event_for(post).audience == Event.Audience.AUTHENTICATED


@pytest.mark.django_db
def test_a_group_restricted_page_gives_a_groups_event(home, calendar, start):
    members = Group.objects.create(name="Members")
    post = _draft(home, calendar, start)
    restriction = PageViewRestriction.objects.create(
        page=post,
        restriction_type=PageViewRestriction.GROUPS,
    )
    restriction.groups.set([members])

    post.save_revision().publish()

    event = event_for(post)
    assert event.audience == Event.Audience.GROUPS
    assert list(event.audience_groups.all()) == [members]


@pytest.mark.django_db
def test_a_password_protected_page_is_for_editors_only(home, calendar, start):
    post = _draft(home, calendar, start)
    PageViewRestriction.objects.create(
        page=post,
        restriction_type=PageViewRestriction.PASSWORD,
        password="secret",
    )

    post.save_revision().publish()

    event = event_for(post)
    assert event.audience == Event.Audience.GROUPS
    assert not event.audience_groups.exists()


@pytest.mark.django_db
def test_the_command_repairs_a_privacy_change(home, calendar, start):
    post = _published(home, calendar, start)
    PageViewRestriction.objects.create(page=post, restriction_type=PageViewRestriction.LOGIN)
    assert event_for(post).audience == ""

    call_command("sync_calendar_events")

    assert event_for(post).audience == Event.Audience.AUTHENTICATED


@pytest.mark.django_db
def test_the_summary_links_to_the_post_and_its_editor(
    client,
    admin_user,
    home,
    calendar,
    start,
):
    post = _published(home, calendar, start)
    client.force_login(admin_user)

    body = client.get(event_url("event_detail", calendar, event_for(post))).content.decode()

    assert f'href="{post.url}"' in body
    assert f'href="/admin/pages/{post.pk}/edit/"' in body


@pytest.mark.parametrize(
    ("calendar_set", "start_set", "end_minutes", "message"),
    [
        (True, False, None, "calendar and a start"),
        (False, True, None, "calendar and a start"),
        (True, True, -30, "after the start"),
        (True, True, MAX_DURATION + 1, "at most"),
    ],
)
@pytest.mark.django_db
def test_the_event_fields_are_validated(
    calendar,
    start,
    calendar_set,
    start_set,
    end_minutes,
    message,
):
    post = BlogPage(
        title="Fair",
        event_calendar=calendar if calendar_set else None,
        event_start=start if start_set else None,
        event_end=start + timedelta(minutes=end_minutes) if end_minutes else None,
    )

    with pytest.raises(ValidationError, match=message):
        post.clean_calendar_event()


@pytest.mark.django_db
def test_valid_event_fields_pass(calendar, start):
    post = BlogPage(title="Fair", event_calendar=calendar, event_start=start)

    post.clean_calendar_event()


@pytest.mark.django_db
def test_the_command_removes_an_expired_posts_event(home, calendar, start):
    post = _published(home, calendar, start)
    BlogPage.objects.filter(pk=post.pk).update(
        expire_at=timezone.now() - timedelta(minutes=1),
    )

    call_command("publish_scheduled")

    assert not BlogPage.objects.get(pk=post.pk).live
    assert event_for(post) is not None
    call_command("sync_calendar_events")
    assert event_for(post) is None


@pytest.mark.django_db
def test_an_unpublished_post_gives_no_read_more_link(client, home, calendar, start):
    post = _published(home, calendar, start)
    Page.objects.filter(pk=post.pk).update(live=False)

    body = client.get(event_url("event_detail", calendar, event_for(post))).content.decode()

    assert f'href="{post.url}"' not in body
    assert "Read more" not in body


@pytest.mark.django_db
def test_the_command_goes_on_after_a_failing_page(home, calendar, start, monkeypatch):
    broken = _published(home, calendar, start, slug="broken")
    broken.title = "Broken"
    broken.save()
    fine = _published(home, calendar, start, slug="fine")
    Event.objects.all().delete()
    original = BlogPage.get_calendar_event_data

    def fail_for_broken(self):
        if self.title == "Broken":
            raise RuntimeError("boom")
        return original(self)

    monkeypatch.setattr(BlogPage, "get_calendar_event_data", fail_for_broken)

    with pytest.raises(CommandError, match="1 pages could not be synced"):
        call_command("sync_calendar_events")

    assert event_for(fine) is not None
    assert event_for(broken) is None


@pytest.mark.django_db
def test_an_alias_does_not_get_its_own_event(home, calendar, start):
    post = _published(home, calendar, start)

    post.create_alias(update_slug="fair-alias")

    assert Event.objects.count() == 1
    UnpublishPageAction(post).execute(skip_permission_checks=True)
    assert not Event.objects.exists()


@pytest.mark.django_db
def test_a_failing_sync_does_not_half_publish(home, calendar, start, monkeypatch):
    post = _draft(home, calendar, start)

    def fail(self):
        raise RuntimeError

    monkeypatch.setattr(BlogPage, "get_calendar_event_data", fail)

    with pytest.raises(RuntimeError):
        post.save_revision().publish()

    assert not BlogPage.objects.get(pk=post.pk).live
    assert not Event.objects.exists()


@pytest.mark.django_db
def test_the_command_twice_keeps_one_event_per_post(home, calendar, start):
    _published(home, calendar, start)

    call_command("sync_calendar_events")
    call_command("sync_calendar_events")

    assert Event.objects.count() == 1


@pytest.mark.django_db
def test_a_restricted_parent_gives_a_logged_in_event(home, calendar, start):
    index = Page(title="Blog", slug="blog")
    home.add_child(instance=index)
    PageViewRestriction.objects.create(page=index, restriction_type=PageViewRestriction.LOGIN)

    post = _published(index, calendar, start)

    assert event_for(post).audience == Event.Audience.AUTHENTICATED


@pytest.mark.django_db
def test_two_group_restrictions_give_the_common_groups(home, calendar, start):
    members = Group.objects.create(name="Members")
    staff = Group.objects.create(name="Staff")
    other = Group.objects.create(name="Other")
    index = Page(title="Blog", slug="blog")
    home.add_child(instance=index)
    parent_restriction = PageViewRestriction.objects.create(
        page=index,
        restriction_type=PageViewRestriction.GROUPS,
    )
    parent_restriction.groups.set([members, staff])
    post = _draft(index, calendar, start)
    restriction = PageViewRestriction.objects.create(
        page=post,
        restriction_type=PageViewRestriction.GROUPS,
    )
    restriction.groups.set([members, other])

    post.save_revision().publish()

    event = event_for(post)
    assert event.audience == Event.Audience.GROUPS
    assert list(event.audience_groups.all()) == [members]
