"""Only the guest-to-account handoff. Cart editing belongs to Phase 4."""

from django.db import transaction
from django.db.models import Q

from .models import Cart, CartItem, Product, Recommendation, User


def _move_line(line, destination):
    """Move one complete line and its attribution together under the login locks."""
    if line.recommendation_id:
        # The only permitted reparenting of a display. Keep its PK and acceptance.
        Recommendation.objects.filter(
            pk=line.recommendation_id, cart_id=line.cart_id,
        ).update(cart=destination)
    CartItem.objects.filter(pk=line.pk).update(cart=destination)
    line.cart = destination


@transaction.atomic
def associate_guest_cart(user, token):
    """Give the guest cart priority. Return whether any quantities were saved."""
    User.objects.select_for_update().get(pk=user.pk)
    carts = list(
        Cart.objects.select_for_update(of=("self",))
        .filter(Q(user=user) | Q(user=None, session_id=token),
                status=Cart.Status.OPEN, order__isnull=True)
        .order_by("-created_at", "-pk")
    )
    guest = next((cart for cart in carts if cart.user_id is None), None)
    if not guest:
        return False
    guest.user = user
    guest.save(update_fields=["user"])

    lines = list(
        CartItem.objects.select_for_update().filter(cart__in=carts)
        .order_by("cart_id", "product_id")
    )
    stock = {
        p.pk: p.stock if p.active else 0
        for p in Product.objects.select_for_update()
        .filter(pk__in={line.product_id for line in lines}).order_by("pk")
    }
    active = {}
    overflow = None
    for line in lines:
        if line.cart_id != guest.pk:
            continue
        limit = stock[line.product_id]
        if line.quantity > limit:
            if overflow is None:
                overflow = Cart.objects.create(
                    user=user, session_id=guest.session_id, status=Cart.Status.SAVED
                )
            # A recommendation belongs to one cart, so keep its entire line together.
            if limit == 0 or line.recommendation_id:
                _move_line(line, overflow)
                continue
            CartItem.objects.create(
                cart=overflow, product_id=line.product_id, quantity=line.quantity - limit,
            )
            line.quantity = limit
            line.save(update_fields=["quantity"])
        active[line.product_id] = line

    saved = overflow is not None
    for cart in carts:
        if cart.pk == guest.pk:
            continue
        cart.status = Cart.Status.SAVED
        cart.save(update_fields=["status"])
        for line in lines:
            if line.cart_id != cart.pk:
                continue
            current = active.get(line.product_id)
            room = stock[line.product_id] - (current.quantity if current else 0)
            # One composite line has only one possible origin. Keep unlike origins
            # separate, and never split an account recommendation across two carts.
            if not room or (current and current.recommendation_id != line.recommendation_id):
                saved = True
                continue
            if not current and line.quantity <= room:
                _move_line(line, guest)
                active[line.product_id] = line
                continue
            if line.recommendation_id:
                saved = True
                continue
            take = min(room, line.quantity)
            if current:
                current.quantity += take
                current.save(update_fields=["quantity"])
            else:
                active[line.product_id] = CartItem.objects.create(
                    cart=guest, product_id=line.product_id, quantity=take
                )
            if line.quantity == take:
                line.delete()
            else:
                line.quantity -= take
                line.save(update_fields=["quantity"])
                saved = True
    return saved
