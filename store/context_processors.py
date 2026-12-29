from django.db.models import Sum

from .models import Cart, CartItem


def cart_indicator(request):
    """Reading a storefront page should never create a session cart."""
    if request.user.is_authenticated:
        carts = Cart.objects.filter(user=request.user)
    elif token := request.session.get(Cart.SESSION_KEY):
        carts = Cart.objects.filter(user=None, session_id=token)
    else:
        return {"cart_count": 0}
    lines = CartItem.objects.filter(
        cart__in=carts.filter(status=Cart.Status.OPEN, order__isnull=True)
    )
    return {"cart_count": lines.aggregate(count=Sum("quantity", default=0))["count"]}
