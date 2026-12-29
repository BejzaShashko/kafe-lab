from django.contrib.auth.views import LogoutView
from django.urls import path

from . import reports, shop, views

urlpatterns = [
    path("", views.catalogue, name="catalogue"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("cart/", shop.cart, name="cart"),
    path("cart/add/<int:pk>/", shop.change_cart, {"operation": "add"}, name="cart_add"),
    path("cart/update/<int:pk>/", shop.change_cart, {"operation": "update"}, name="cart_update"),
    path("cart/remove/<int:pk>/", shop.change_cart, {"operation": "remove"}, name="cart_remove"),
    path("cart/offer/<int:pk>/", shop.offer, name="offer"),
    path("checkout/", shop.checkout, name="checkout"),
    path("payment/", shop.payment, name="payment"),
    path("orders/<int:pk>/", shop.delivery, name="delivery"),
    path("reports/", reports.reports, name="reports"),
    path("register/", views.register, name="register"),
    path("login/", views.sign_in, name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", views.profile, name="profile"),
]
