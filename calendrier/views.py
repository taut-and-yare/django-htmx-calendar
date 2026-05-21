from django.http import HttpResponse


def daily_view(request, calendar_slug, year=None, month=None, day=None):
    return HttpResponse(status=501)


def weekly_view(request, calendar_slug, year=None, week=None):
    return HttpResponse(status=501)


def monthly_view(request, calendar_slug, year=None, month=None):
    return HttpResponse(status=501)


def yearly_view(request, calendar_slug, year=None):
    return HttpResponse(status=501)


def daily_swap_day(request, calendar_slug, year, month, day):
    return HttpResponse(status=501)


def weekly_swap_day(request, calendar_slug, iso_date):
    return HttpResponse(status=501)


def monthly_swap_day(request, calendar_slug, iso_date):
    return HttpResponse(status=501)


def yearly_swap_month(request, calendar_slug, year, month):
    return HttpResponse(status=501)


def add_event_view(request, calendar_slug):
    return HttpResponse(status=501)


def edit_event_view(request, calendar_slug, event_pk):
    return HttpResponse(status=501)


def delete_event_view(request, calendar_slug, event_pk):
    return HttpResponse(status=501)
