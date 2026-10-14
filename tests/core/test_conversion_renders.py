"""Temporary. Proves that replacing cotton components with includes changes
no markup. Deleted at the end of plan Task 3, with tests/core/golden/."""

import os
import re
from http import HTTPStatus
from pathlib import Path

import pytest
from django.urls import reverse

GOLDEN_DIR = Path(__file__).parent / "golden"
WRITE = os.environ.get("CAL_WRITE_GOLDEN") == "1"

# March 2026 is in the past, so no cell is "today" and renders are stable.
# The yearly view marks today, so it renders a year that is over.
VIEWS = {
    "monthly": {"year": 2026, "month": 3},
    "weekly": {"year": 2026, "week": 11},
    "daily": {"year": 2026, "month": 3, "day": 10},
    "yearly": {"year": 2025},
}


def normalise(html):
    """Collapse whitespace, drop it between tags, and mask event ids."""
    html = re.sub(r"\s+", " ", html)
    html = re.sub(r">\s+<", "><", html)
    html = re.sub(r"/event/\d+/", "/event/N/", html)
    return html.strip()


@pytest.mark.django_db
@pytest.mark.parametrize("mode", sorted(VIEWS))
@pytest.mark.parametrize("fragment", [False, True], ids=["page", "fragment"])
@pytest.mark.parametrize("as_staff", [False, True], ids=["anonymous", "staff"])
def test_render_matches_saved_render(  # noqa: PLR0913
    client,
    populated_calendar,
    staff_user,
    mode,
    fragment,
    as_staff,
):
    if as_staff:
        client.force_login(staff_user)
    url = reverse(
        f"htmx_calendar:{mode}",
        kwargs={"calendar_slug": populated_calendar.slug, **VIEWS[mode]},
    )
    headers = {"HTTP_HX_REQUEST": "true"} if fragment else {}

    resp = client.get(url, **headers)

    assert resp.status_code == HTTPStatus.OK
    body = normalise(resp.content.decode())
    shape = "fragment" if fragment else "page"
    who = "staff" if as_staff else "anonymous"
    path = GOLDEN_DIR / f"{mode}-{shape}-{who}.html"
    if WRITE:
        GOLDEN_DIR.mkdir(exist_ok=True)
        path.write_text(body)
        return
    assert body == normalise(path.read_text())
