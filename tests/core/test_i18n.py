import re
from datetime import datetime

import pytest
from django.urls import reverse
from django.utils import timezone
from django.utils import translation

from htmx_calendar.calendar_utils import month_names
from htmx_calendar.models import Calendar
from htmx_calendar.models import EventInCalendar
from htmx_calendar.options import label_display_choices
from htmx_calendar.options import template_set_choices
from htmx_calendar.services import get_monthly_context
from tests.core.helpers import linked_event


def _fragment(client, calendar, mode, **kwargs):
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": calendar.slug, **kwargs},
    )
    return client.get(url, HTTP_HX_REQUEST="true").content.decode()


def _monthly_fragment(client, calendar):
    return _fragment(client, calendar, "monthly", year=2026, month=3)


def _weekly_fragment(client, calendar):
    return _fragment(client, calendar, "weekly", year=2026, week=11)


def _events_on_10_march(event_factory, calendar, count):
    tz = timezone.get_current_timezone()
    for index in range(count):
        start = timezone.make_aware(datetime(2026, 3, 10, 9 + index, 0), tz)  # noqa: DTZ001
        linked_event(event_factory, calendar, title=f"Event {index}", dtstart=start)


@pytest.mark.django_db
def test_weekday_names_follow_the_active_language(calendar):
    with translation.override("en"):
        english = get_monthly_context(calendar, year=2026, month=3)["WEEKDAYS_ABBR"]
    with translation.override("fr"):
        french = get_monthly_context(calendar, year=2026, month=3)["WEEKDAYS_ABBR"]

    assert english[0] == "Mon"
    assert len(french) == len(english)
    assert french != english


def test_month_names_follow_the_active_language():
    with translation.override("en"):
        assert month_names(abbreviated=False)[0] == "January"
    with translation.override("fr"):
        assert month_names(abbreviated=False)[0] == "janvier"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("count", "expected"),
    [(3, "+1 more</p>"), (4, "+2 more</p>")],
)
def test_overflow_line_counts_the_hidden_events(
    client,
    calendar,
    event_factory,
    count,
    expected,
):
    _events_on_10_march(event_factory, calendar, count)

    assert expected in _monthly_fragment(client, calendar)


@pytest.mark.django_db
def test_two_events_show_no_overflow_line(client, calendar, event_factory):
    _events_on_10_march(event_factory, calendar, 2)

    assert "more</p>" not in _monthly_fragment(client, calendar)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("count", "expected"),
    [(3, "+1 autre</p>"), (4, "+2 autres</p>")],
)
def test_overflow_line_is_french_with_plural_forms(  # noqa: PLR0913
    client,
    calendar,
    event_factory,
    settings,
    count,
    expected,
):
    settings.LANGUAGE_CODE = "fr"
    _events_on_10_march(event_factory, calendar, count)

    body = _monthly_fragment(client, calendar)

    assert expected in body
    assert "more" not in body


def _text(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def _title(body):
    return _text(re.search(r"<h1[^>]*>(.*?)</h1>", body, re.DOTALL).group(1))


@pytest.mark.django_db
def test_month_title_names_the_year(client, calendar):
    assert _title(_monthly_fragment(client, calendar)) == "March 2026"


@pytest.mark.django_db
def test_month_title_is_french(client, calendar, settings):
    settings.LANGUAGE_CODE = "fr"

    assert _title(_monthly_fragment(client, calendar)) == "mars 2026"


@pytest.mark.django_db
def test_year_view_month_headings_leave_out_the_year(client, calendar):
    body = _fragment(client, calendar, "yearly", year=2026)

    headings = [_text(h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", body, re.DOTALL)]

    assert headings[:3] == ["January", "February", "March"]
    assert len(headings) == 12  # noqa: PLR2004


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("week", "title"),
    [
        (11, "9 – 15 March 2026"),
        (14, "30 March – 5 April 2026"),
    ],
)
def test_week_title_gives_the_dates(client, calendar, week, title):
    body = _fragment(client, calendar, "weekly", year=2026, week=week)

    assert _title(body) == title


@pytest.mark.django_db
def test_week_title_across_two_years_names_both(client, calendar):
    body = _fragment(client, calendar, "weekly", year=2026, week=1)

    assert _title(body) == "29 December 2025 – 4 January 2026"


@pytest.mark.django_db
def test_week_title_is_french(client, calendar, settings):
    settings.LANGUAGE_CODE = "fr"

    assert _title(_weekly_fragment(client, calendar)) == "9 – 15 mars 2026"


def test_status_labels_are_french():
    with translation.override("fr"):
        assert str(EventInCalendar.Status.PUBLISHED.label) == "Publié"
        assert str(EventInCalendar.Status.REJECTED.label) == "Rejeté"


def test_label_display_strings_are_french():
    with translation.override("fr"):
        choices = [(value, str(label)) for value, label in label_display_choices()]
        verbose_name = str(Calendar._meta.get_field("label_display").verbose_name)  # noqa: SLF001

    assert choices == [
        ("", "Valeur par défaut du projet"),
        ("none", "Rien"),
        ("legend", "Légende"),
        ("filter", "Légende avec filtre"),
    ]
    assert verbose_name == "étiquettes au-dessus de la grille"


def test_visible_hour_strings_are_french():
    fields = [
        Calendar._meta.get_field(name)  # noqa: SLF001
        for name in ("visible_start_hour", "visible_end_hour")
    ]
    with translation.override("fr"):
        names = [str(field.verbose_name) for field in fields]
        help_texts = {str(field.help_text) for field in fields}

    assert names == ["la grille horaire commence à", "la grille horaire se termine à"]
    assert help_texts == {"Dans les vues semaine et jour."}


def test_project_default_strings_are_french():
    with translation.override("fr"):
        blank = str(template_set_choices()[0][1])
        help_text = str(Calendar._meta.get_field("views").help_text)  # noqa: SLF001

    assert blank == "Valeur par défaut du projet"
    assert help_text == "Ne cochez rien pour utiliser la valeur par défaut du projet."
