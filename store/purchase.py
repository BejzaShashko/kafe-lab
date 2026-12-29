"""Cart ownership, price calculations and the simulated checkout transaction."""

from decimal import Decimal
from secrets import token_urlsafe

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .catalogue import describe
from .models import (
    Cart, CartItem, Compatibility, Order, OrderItem, Payment, Product, Recommendation,
    Shipment, User,
)


def active_cart(request, *, create=False, lock=False):
    """Always derive ownership from the current account or opaque guest token."""
    carts = Cart.objects.filter(status=Cart.Status.OPEN, order__isnull=True)
    if lock:
        carts = carts.select_for_update(of=("self",))
    if request.user.is_authenticated:
        if create:
            User.objects.select_for_update().get(pk=request.user.pk)
        cart = carts.filter(user=request.user).order_by("-created_at", "-pk").first()
        if not cart and create:
            cart = Cart.objects.create(user=request.user, session_id=token_urlsafe(32))
        return cart
    if create:
        Cart.for_guest_session(request.session)
    token = request.session.get(Cart.SESSION_KEY)
    if token:
        return carts.filter(user=None, session_id=token).first()
    return None


def summary(cart, *, lock=False):
    lines = CartItem.objects.filter(cart=cart).select_related("product__category").order_by("product_id")
    if lock:
        lines = lines.select_for_update(of=("self", "product"))
    subtotal = total = Decimal("0.00")
    snapshot = []
    available = True
    for line in lines:
        product = line.product
        line.card = describe(product)
        line.available = product.active and line.quantity <= product.stock
        available = available and line.available
        line.unit_price = product.sale_price()
        line.amount = line.unit_price * line.quantity
        subtotal += product.price * line.quantity
        total += line.amount
        snapshot.append([product.pk, line.quantity, str(line.unit_price), line.recommendation_id])
    return {
        "lines": lines, "subtotal": subtotal, "discount": subtotal - total,
        "total": total, "available": available and bool(snapshot), "snapshot": snapshot,
    }


@transaction.atomic
def edit_cart(request, product_id, operation, quantity=None):
    cart = active_cart(request, create=operation == "add", lock=True)
    if not cart:
        raise ValidationError("Кошничката е празна.")
    line = cart.items.filter(product_id=product_id).first()
    if operation == "remove":
        if line:
            line.delete()
        return
    product = Product.objects.select_for_update().filter(pk=product_id, active=True).first()
    if not product or (operation == "update" and not line):
        raise ValidationError("Производот не е достапен во кошничката.")
    if line and operation == "add":
        quantity += line.quantity
    if not 1 <= quantity <= product.stock:
        raise ValidationError("Избраната количина не е достапна. Провери ја залихата.")
    if line:
        line.quantity = quantity
        line.save(update_fields=["quantity"])
    else:
        CartItem.objects.create(cart=cart, product=product, quantity=quantity)
    return cart


def display_offer(cart, base_id):
    """Called once on the cart page reached immediately after an add."""
    if not cart.items.filter(product_id=base_id, product__active=True).exists():
        return None
    rule = (
        Compatibility.objects.filter(
            base_product_id=base_id, complementary_product__active=True,
            complementary_product__stock__gt=0,
        )
        .exclude(complementary_product_id__in=cart.items.values("product_id"))
        .select_related("base_product__category", "complementary_product__category")
        .order_by("priority", "pk").first()
    )
    if rule:
        return Recommendation.objects.create(cart=cart, rule=rule)
    return None


@transaction.atomic
def accept_offer(request, pk):
    cart = active_cart(request, lock=True)
    if not cart:
        raise ValidationError("Кошничката е празна.")
    offer = cart.recommendations.select_for_update().filter(pk=pk, accepted=False).first()
    if not offer:
        raise ValidationError("Препораката веќе не е достапна.")
    product = Product.objects.select_for_update().get(pk=offer.rule.complementary_product_id)
    # Recommendation.clean rechecks the base, current stock and duplicate lines.
    offer.accepted = True
    offer.save(update_fields=["accepted"])
    CartItem.objects.create(cart=cart, product=product, quantity=1, recommendation=offer)


@transaction.atomic
def complete_purchase(request, pending):
    cart = active_cart(request, lock=True)
    if not cart or cart.pk != pending["cart_id"]:
        raise ValidationError("Ова плаќање веќе не е активно.")
    basket = summary(cart, lock=True)
    if not basket["available"] or basket["snapshot"] != pending["snapshot"]:
        raise ValidationError("Кошничката, цената или залихата е променета. Провери ја нарачката.")

    now = timezone.now()
    order = Order.objects.create(
        user=request.user, cart=cart, sales_channel="web", status="paid",
        delivery_address=pending["address"], total=basket["total"], created_at=now,
    )
    for line in basket["lines"]:
        OrderItem.objects.create(
            order=order, product=line.product, quantity=line.quantity,
            unit_price=line.unit_price, recommendation_id=line.recommendation_id,
        )
        line.product.stock -= line.quantity
        line.product.save(update_fields=["stock"])
    Payment.objects.create(
        order=order, amount=order.total, status=Payment.Status.SUCCESSFUL,
        provider_reference="DEMO-" + token_urlsafe(12), paid_at=now,
    )
    Shipment.objects.create(
        order=order, phone=pending["phone"], delivery_address=order.delivery_address,
    )
    cart.status = Cart.Status.CONVERTED
    cart.save(update_fields=["status"])
    return order
