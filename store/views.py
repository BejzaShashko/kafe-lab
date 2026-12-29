from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods

from .catalogue import SORTS, TYPES, catalogue_cards, describe
from .forms import DUPLICATE_EMAIL, LoginForm, ProfileForm, RegisterForm
from .models import Cart, CartItem, Product, User


@require_GET
def catalogue(request):
    return render(request, "store/catalogue.html", {
        "cards": catalogue_cards(request.GET),
        "types": TYPES,
        "sorts": SORTS,
        "params": request.GET,
    })


@require_GET
def product_detail(request, pk):
    product = get_object_or_404(Product.objects.select_related("category"), pk=pk, active=True)
    return render(request, "store/detail.html", {"card": describe(product), "product": product})


def _destination(request):
    target = request.POST.get("next") or request.GET.get("next", "")
    if target.startswith("/") and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return ""


@never_cache
@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.user.is_authenticated:
        return redirect("profile")
    form = LoginForm(request, request.POST if request.method == "POST" else None)
    target = _destination(request)
    if form.is_valid():
        login(request, form.user)
        return redirect(target or "profile")
    return render(request, "store/login.html", {"form": form, "next": target})


@never_cache
@sensitive_post_parameters("password1", "password2")
@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("profile")
    form = RegisterForm(request.POST if request.method == "POST" else None)
    target = _destination(request)
    if form.is_valid():
        try:
            with transaction.atomic():
                customer = form.save()
        except IntegrityError:
            if not User.objects.filter(email=form.cleaned_data["email"]).exists():
                raise
            form.add_error("email", DUPLICATE_EMAIL)
        else:
            login(request, customer)
            return redirect(target or "profile")
    return render(request, "store/register.html", {"form": form, "next": target})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def profile(request):
    form = ProfileForm(
        request.POST if request.method == "POST" else None, instance=request.user
    )
    if form.is_valid():
        form.save()
        messages.success(request, "Податоците се зачувани.")
        return redirect("profile")
    saved = CartItem.objects.filter(
        cart__user=request.user, cart__status=Cart.Status.SAVED
    ).select_related("product").order_by("cart_id", "product_id")
    orders = request.user.orders.filter(shipment__isnull=False).select_related("shipment").order_by("-created_at")
    return render(request, "store/profile.html", {"form": form, "saved": saved, "orders": orders})
