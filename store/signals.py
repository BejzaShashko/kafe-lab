"""Keep session-owned cart records when Django rotates the login session."""

from django.contrib.auth.signals import user_logged_in
from django.contrib import messages
from django.dispatch import receiver

from .cart_login import associate_guest_cart
from .models import Cart


@receiver(user_logged_in, dispatch_uid="store.bind_guest_cart")
def bind_guest_cart(sender, request, user, **kwargs):
    if request is None:
        return
    token = request.session.get(Cart.SESSION_KEY)
    if token:
        saved = associate_guest_cart(user, token)
        request.session.pop(Cart.SESSION_KEY, None)
        if saved:
            messages.info(
                request,
                "Дел од производите се зачувани одделно. Провери ги во „Профил“.",
                fail_silently=True,
            )
