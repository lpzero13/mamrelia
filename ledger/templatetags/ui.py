from functools import lru_cache

from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def amount(cents):
    units, rest = divmod(abs(int(cents)), 100)
    return ("-" if cents < 0 else "") + f"{units:,}".replace(",", ".") + f",{rest:02}"


@register.filter
def eur(cents):
    return amount(cents) + "\u00a0€"


@register.simple_tag
@lru_cache(maxsize=60)
def icon(name):
    if not name.replace("-", "").isalnum():
        return ""
    source = (settings.STATIC_ROOT / "icons" / (name + ".svg")).read_text(encoding="utf-8")
    return mark_safe(source[source.index("<svg") :].replace("<svg", '<svg aria-hidden="true"', 1))
