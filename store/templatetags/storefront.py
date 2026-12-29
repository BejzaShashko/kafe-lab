from django import template

register = template.Library()


@register.filter
def mkd(value):
    number = f"{value:,.2f}".removesuffix(".00")
    return number.translate(str.maketrans(",.", ".,")) + " ден."


@register.filter
def percent(value):
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"
