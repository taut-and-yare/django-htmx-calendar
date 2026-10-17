import pytest
from django.core.exceptions import ValidationError
from django.utils import translation

from htmx_calendar.labels import CategoryProvider
from htmx_calendar.labels import Label
from htmx_calendar.labels import calendar_providers
from htmx_calendar.labels import get_provider
from htmx_calendar.labels import group_labels
from htmx_calendar.labels import labels_by_event
from htmx_calendar.labels import narrow_events
from htmx_calendar.models import Calendar
from htmx_calendar.models import Event
from htmx_calendar.models import EventCategory
from htmx_calendar.models import EventInCalendar
from tests.core.helpers import linked_event
from tests.core.labels import InitialProvider

INITIALS = {"initials": "tests.core.labels.InitialProvider"}


def _categorise(calendar, event, *categories):
    EventInCalendar.objects.get(calendar=calendar, event=event).categories.add(*categories)


def _narrow(calendar, keys):
    events = Event.objects.filter(calendar_memberships__calendar=calendar)
    return set(narrow_events(calendar, calendar_providers(calendar), keys, events))


@pytest.fixture
def concert(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Concert", colour="#ff0000")


@pytest.fixture
def talk(calendar):
    return EventCategory.objects.create(calendar=calendar, name="Talk")


@pytest.fixture
def initials_calendar(calendar, settings):
    settings.CALENDAR_LABEL_PROVIDERS = INITIALS
    calendar.label_providers = ["categories", "initials"]
    calendar.save()
    return calendar


@pytest.fixture
def three_events(initials_calendar, concert, talk, event_factory):
    alpha = linked_event(event_factory, initials_calendar, title="Alpha")
    apple = linked_event(event_factory, initials_calendar, title="Apple")
    beta = linked_event(event_factory, initials_calendar, title="Beta")
    _categorise(initials_calendar, alpha, concert)
    _categorise(initials_calendar, apple, talk)
    _categorise(initials_calendar, beta, concert)
    return alpha, apple, beta


@pytest.mark.django_db
def test_colour_must_be_rrggbb(calendar):
    category = EventCategory(calendar=calendar, name="Bad", slug="bad", colour="red")

    with pytest.raises(ValidationError):
        category.full_clean()


@pytest.mark.django_db
def test_categories_sort_by_order_then_name(calendar):
    EventCategory.objects.create(calendar=calendar, name="Zoo", order=0)
    EventCategory.objects.create(calendar=calendar, name="Bar", order=1)
    EventCategory.objects.create(calendar=calendar, name="Apple", order=0)

    keys = [label.key for label in CategoryProvider().labels(calendar)]

    assert keys == ["category:apple", "category:zoo", "category:bar"]


@pytest.mark.django_db
def test_category_labels(calendar, concert, talk):
    assert CategoryProvider().labels(calendar) == [
        Label(key="category:concert", name="Concert", colour="#ff0000", group="Category"),
        Label(key="category:talk", name="Talk", colour=None, group="Category"),
    ]


@pytest.mark.django_db
def test_labels_for_events_stay_within_the_calendar(calendar, site, concert, event_factory):
    other = Calendar.objects.create(site=site, name="Other", slug="other")
    fair = EventCategory.objects.create(calendar=other, name="Fair")
    show = linked_event(event_factory, calendar, title="Show")
    _categorise(calendar, show, concert)
    EventInCalendar.objects.create(
        event=show,
        calendar=other,
        status=EventInCalendar.Status.PUBLISHED,
    ).categories.add(fair)

    found = CategoryProvider().labels_for_events(calendar, [show.pk])

    assert [label.key for label in found[show.pk]] == ["category:concert"]


@pytest.mark.django_db
@pytest.mark.parametrize("count", [1, 6])
def test_labels_for_events_take_one_query(
    calendar,
    concert,
    event_factory,
    count,
    django_assert_num_queries,
):
    events = [linked_event(event_factory, calendar, title=f"E{i}") for i in range(count)]
    for event in events:
        _categorise(calendar, event, concert)

    with django_assert_num_queries(1):
        found = CategoryProvider().labels_for_events(calendar, [e.pk for e in events])

    assert set(found) == {event.pk for event in events}


@pytest.mark.django_db
def test_filter_events_by_category(calendar, concert, talk, event_factory):
    show = linked_event(event_factory, calendar, title="Show")
    lecture = linked_event(event_factory, calendar, title="Lecture")
    _categorise(calendar, show, concert)
    _categorise(calendar, lecture, talk)

    found = CategoryProvider().filter_events(
        calendar,
        Event.objects.all(),
        ["category:concert"],
    )

    assert list(found) == [show]


def test_unknown_provider_is_none():
    assert get_provider("nope") is None


def test_builtin_provider_is_registered():
    provider = get_provider("categories")

    assert isinstance(provider, CategoryProvider)
    assert provider.name == "categories"


def test_host_provider_is_registered(settings):
    settings.CALENDAR_LABEL_PROVIDERS = INITIALS

    provider = get_provider("initials")

    assert isinstance(provider, InitialProvider)
    assert provider.name == "initials"


@pytest.mark.django_db
def test_calendar_providers_follow_the_calendar_options(calendar, settings):
    settings.CALENDAR_LABEL_PROVIDERS = INITIALS
    calendar.label_providers = ["initials", "categories"]
    calendar.save()

    assert [p.name for p in calendar_providers(calendar)] == ["initials", "categories"]


def test_group_labels_keep_first_appearance_order():
    a = Label("category:a", "A", None, "Category")
    b = Label("initial:B", "B", None, "Initial")
    c = Label("category:c", "C", None, "Category")

    assert group_labels([a, b, c]) == [("Category", [a, c]), ("Initial", [b])]


@pytest.mark.parametrize(
    ("colour", "expected"),
    [
        ("#a1B2c3", "#a1B2c3"),
        (None, None),
        ("red", None),
        ("#fff", None),
        ("#ff0000; x", None),
    ],
)
def test_css_colour_accepts_only_rrggbb(colour, expected):
    assert Label("k", "n", colour, "g").css_colour == expected


@pytest.mark.django_db
def test_keys_in_one_group_combine_with_or(initials_calendar, three_events):
    keys = ["category:concert", "category:talk"]

    assert _narrow(initials_calendar, keys) == set(three_events)


@pytest.mark.django_db
def test_keys_across_groups_combine_with_and(initials_calendar, three_events):
    alpha, _apple, _beta = three_events

    assert _narrow(initials_calendar, ["category:concert", "initial:A"]) == {alpha}


@pytest.mark.django_db
def test_or_within_and(initials_calendar, three_events):
    alpha, _apple, beta = three_events
    keys = ["category:concert", "initial:A", "initial:B"]

    assert _narrow(initials_calendar, keys) == {alpha, beta}


@pytest.mark.django_db
def test_unknown_keys_are_ignored(initials_calendar, three_events):
    keys = ["category:nope", "colour:blue"]

    assert _narrow(initials_calendar, keys) == set(three_events)


@pytest.mark.django_db
def test_unknown_keys_do_not_block_known_ones(initials_calendar, three_events):
    _alpha, _apple, beta = three_events

    assert _narrow(initials_calendar, ["category:nope", "initial:B"]) == {beta}


@pytest.mark.django_db
def test_labels_by_event_merge_providers_in_order(initials_calendar, three_events):
    alpha = three_events[0]

    found = labels_by_event(
        initials_calendar,
        calendar_providers(initials_calendar),
        [alpha.pk],
    )

    assert [label.key for label in found[alpha.pk]] == ["category:concert", "initial:A"]


def test_event_category_verbose_names():
    assert EventCategory._meta.verbose_name == "event category"
    assert EventCategory._meta.verbose_name_plural == "event categories"


@pytest.mark.django_db
def test_category_legend_group_is_translated_to_french(calendar, concert):
    with translation.override("fr"):
        assert CategoryProvider().labels(calendar)[0].group == "Catégorie"


@pytest.mark.django_db
def test_a_duplicate_category_name_fails_validation(calendar, concert):
    with pytest.raises(ValidationError):
        EventCategory(calendar=calendar, name="Concert").full_clean()
