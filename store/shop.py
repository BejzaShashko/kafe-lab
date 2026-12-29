"""Storefront cart, checkout and order tracking."""

from decimal import Decimal
from secrets import token_urlsafe

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .catalogue import describe
from .forms import DeliveryForm
from .models import Order, Shipment
from .purchase import accept_offer, active_cart, complete_purchase, display_offer, edit_cart, summary


@require_POST
def change_cart(request, pk, operation):
    try:
        quantity = None if operation == "remove" else int(request.POST.get("quantity", ""))
        cart = edit_cart(request, pk, operation, quantity)
    except ValueError:
        messages.error(request, "Внеси цел број на парчиња.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        request.session.pop("checkout", None)
        request.session.pop("offer", None)
        if operation == "add":
            request.session["added"] = [cart.pk, pk]
    return redirect("cart")


@never_cache
@require_GET
def cart(request):
    current = active_cart(request)
    context = summary(current)
    added = request.session.pop("added", None)
    if current and added and added[0] == current.pk:
        try:
            suggestion = display_offer(current, added[1])
        except ValidationError:
            suggestion = None  # Eligibility changed between selection and display.
        if suggestion:
            request.session["offer"] = suggestion.pk
            card = describe(suggestion.rule.complementary_product)
            context.update(
                offer=suggestion, card=card, base=describe(suggestion.rule.base_product),
                combined=context["total"] + card.product.sale_price(),
            )
    return render(request, "store/cart.html", context)


@require_POST
def offer(request, pk):
    if request.session.get("offer") != pk:
        return redirect("cart")
    request.session.pop("offer")
    if request.POST.get("action") == "accept":
        try:
            accept_offer(request, pk)
        except ValidationError:
            messages.info(request, "Препораката веќе не е достапна. Кошничката остана непроменета.")
        else:
            request.session.pop("checkout", None)
    return redirect("cart")


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def checkout(request):
    current = active_cart(request)
    basket = summary(current)
    if not basket["available"]:
        messages.info(request, "Провери ги производите и залихата пред плаќање.")
        return redirect("cart")
    user = request.user
    form = DeliveryForm(request.POST if request.method == "POST" else None, initial={
        "recipient": user.get_full_name(), "phone": user.phone,
        "city": user.city, "address": user.address,
    })
    if form.is_valid():
        details = form.cleaned_data
        request.session["checkout"] = {
            "token": token_urlsafe(24), "user_id": user.pk, "cart_id": current.pk,
            "phone": details["phone"], "snapshot": basket["snapshot"],
            "address": "{recipient}, {address}, {postal_code} {city}".format(**details),
            "total": str(basket["total"]),
        }
        return redirect("payment")
    return render(request, "store/checkout.html", {**basket, "form": form})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def payment(request):
    """A local two-outcome simulator. No card fields or remote requests."""
    pending = request.session.get("checkout")
    if not pending or pending["user_id"] != request.user.pk:
        return redirect("cart")
    if request.method == "POST":
        if request.POST.get("token") != pending["token"]:
            messages.error(request, "Плаќањето е променето. Провери ги податоците.")
            return redirect("checkout")
        action = request.POST.get("action")
        if action == "decline":
            messages.info(request, "Плаќањето е одбиено. Обиди се повторно или откажи.")
            return redirect("payment")
        request.session.pop("checkout")
        if action == "approve":
            try:
                order = complete_purchase(request, pending)
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
            else:
                return redirect("delivery", pk=order.pk)
        return redirect("cart")
    return render(request, "store/payment.html", {
        "token": pending["token"], "total": Decimal(pending["total"]), "address": pending["address"],
    })


STEPS = [
    (Shipment.Status.CREATED, "Креирана пратка", "Нарачката се подготвува за испорака"),
    (Shipment.Status.PREPARED, "Подготвена пратка", "Пратката е спакувана"),
    (Shipment.Status.HANDED_OVER, "Предадена на курир", "Курирот ја презел пратката"),
    (Shipment.Status.IN_TRANSIT, "Во достава", "Пратката е на пат до адресата"),
    (Shipment.Status.DELIVERED, "Доставена", "Пратката е примена"),
]


@never_cache
@login_required
@require_GET
def delivery(request, pk):
    order = get_object_or_404(
        Order.objects.select_related("shipment", "payment"), pk=pk, user=request.user
    )
    if not hasattr(order, "shipment"):
        raise Http404
    shipment = order.shipment
    steps = STEPS
    if shipment.status in (Shipment.Status.FAILED, Shipment.Status.CANCELLED):
        text = ("Следува нов обид за достава." if shipment.status == Shipment.Status.FAILED
                else "Пратката е откажана по три неуспешни обиди.")
        steps = STEPS[:-1] + [(shipment.status, shipment.get_status_display(), text)]
    index = next(i for i, step in enumerate(steps) if step[0] == shipment.status)
    lines = order.items.select_related("product__category").order_by("pk")
    for line in lines:
        line.card = describe(line.product)
    return render(request, "store/delivery.html", {
        "order": order, "shipment": shipment, "lines": lines, "steps": steps, "index": index,
    })
