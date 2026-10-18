"""Objects that other apps own and put in calendars, for the tests."""

from django.db import models


class Article(models.Model):
    """A source with ``get_absolute_url``."""

    title = models.CharField(max_length=100)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return f"/articles/{self.pk}/"


class Notice(models.Model):
    """A source that names its page and its editor for the calendar."""

    title = models.CharField(max_length=100)

    def __str__(self):
        return self.title

    def get_calendar_event_url(self, request):  # noqa: ARG002
        return f"/notices/{self.pk}/"

    def get_calendar_event_edit_url(self, request):  # noqa: ARG002
        return f"/admin/notices/{self.pk}/"


class Memo(models.Model):
    """A source without any URL."""

    title = models.CharField(max_length=100)

    def __str__(self):
        return self.title
