"""Presentation of the existing catalogue fields without duplicating product data."""

import re
from dataclasses import dataclass

from .models import Product


TYPES = {"drippers": "Држачи", "filters": "Филтри"}
SORTS = {
    "price_asc": "Цена растечки",
    "price_desc": "Цена опаѓачки",
    "name": "По назив",
}
PHOTOS = {
    301: "products/v60-red.jpg",
    302: "products/v60-filters-02.jpg",
    303: "store/images/catalogue-reference.png",
}


@dataclass
class ProductCard:
    product: Product
    kind: str
    title: str
    subtitle: str
    image: str
    specs: dict
    brand: str = ""
    series: str = ""
    photo_in_mockup: bool = False

    @property
    def type_label(self):
        return TYPES.get(self.kind, self.product.category.name)

    @property
    def line_title(self):
        size = self.specs.get("Големина")
        return f"{self.title} · {size}" if self.kind == "filters" and size else self.title


def describe(product):
    """Recognize the seed's Hario naming convention, retain other names verbatim."""
    name = product.name.casefold()
    kind = ""
    if "држач" in name:
        kind = "drippers"
    elif "филтр" in name or "филтер" in name:
        kind = "filters"

    card = ProductCard(
        product, kind, product.name, product.category.name, PHOTOS.get(product.pk, ""),
        {"Категорија": product.category.name}, photo_in_mockup=product.pk == 303,
    )
    match = re.fullmatch(r"(Hario) (V60) (\d+) – (.+)", product.name, re.IGNORECASE)
    if not match or not kind:
        return card
    brand, series, size, variant = match.groups()
    card.brand = brand
    card.series = series
    card.specs = {}
    if "керамички" in product.description.casefold():
        card.specs["Материјал"] = "Керамика"
    card.specs["Големина"] = size
    if kind == "drippers":
        color = variant.casefold().removesuffix(" држач")
        card.title = f"Држач {series} · {size}"
        card.subtitle = f"{brand} · {color.capitalize()}"
        card.specs["Боја"] = {"црвен": "Црвена", "бел": "Бела"}.get(color, color.capitalize())
    else:
        card.title = f"{variant.capitalize()} {series}"
        card.subtitle = size
        if pack := re.search(r"(\d+) хартиени филтри", product.description):
            card.specs["Пакување"] = f"{pack[1]} парчиња"
            card.subtitle += f" · {card.specs['Пакување']}"
    return card


def catalogue_cards(params):
    products = Product.objects.filter(active=True).select_related("category").order_by("pk")
    if params.get("stock") == "1":
        products = products.filter(stock__gt=0)
    if params.get("discount") == "1":
        products = products.filter(discount__gt=0)

    # This small local catalogue uses C collation. Unicode casefold also matches
    # Macedonian search terms when PostgreSQL's default UPPER does not.
    terms = params.get("q", "").casefold().split()
    kind = params.get("type")
    cards = []
    for product in products:
        card = describe(product)
        if kind in TYPES and kind != card.kind:
            continue
        text = f"{product.name} {product.category.name} {product.description}".casefold()
        if all(term in text for term in terms):
            cards.append(card)

    sort = params.get("sort")
    if sort in ("price_asc", "price_desc"):
        cards.sort(key=lambda c: c.product.sale_price(), reverse=sort == "price_desc")
    elif sort == "name":
        cards.sort(key=lambda c: c.title.casefold())
    else:
        cards.sort(key=lambda c: (c.kind or "other", c.product.pk))
    return cards
