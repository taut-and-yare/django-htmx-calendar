from django import template

register = template.Library()


@register.simple_tag(name="range")
def range_tag(start, end=None):
    if end is None:
        start, end = 0, start
    return range(int(start), int(end))
