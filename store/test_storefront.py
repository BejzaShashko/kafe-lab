"""Phase 3 customer-facing regression tests."""

from decimal import Decimal
from secrets import token_urlsafe

from django.contrib.auth import SESSION_KEY
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from .models import Cart, CartItem, Compatibility, Order, OrderItem, Product, Recommendation, User


class CatalogueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.red = Product.objects.get(pk=301)
        cls.filters = Product.objects.get(pk=302)

    def catalogue(self, **params):
        return self.client.get(reverse("catalogue"), params)

    def ids(self, **params):
        return [card.product.pk for card in self.catalogue(**params).context["cards"]]

    def test_catalogue_is_dynamic_and_does_not_create_a_cart(self):
        response = self.catalogue()
        self.assertContains(response, "Држач V60 · 02", count=2)
        self.assertContains(response, "Хартиени филтри V60")
        self.assertContains(response, "1.850 ден.")
        self.assertContains(response, "Кошничка (0)")
        self.assertContains(response, "v60-red.jpg")
        self.assertEqual(self.ids(), [301, 303, 302])
        extra = Product.objects.create(
            category=self.red.category, name="Мелница", price=Decimal("123.45"), stock=2
        )
        self.assertContains(self.catalogue(), extra.name)
        self.assertContains(self.catalogue(), "123,45 ден.")
        self.assertFalse(Cart.objects.exists())

    def test_macedonian_search_and_type_filters_preserve_category(self):
        self.assertEqual(self.ids(q="   ЦРВЕН  "), [301])
        self.assertEqual(self.ids(q="фИлТРи", type="filters"), [302])
        self.assertEqual(self.ids(q="V60", type="drippers"), [301, 303])
        self.assertEqual(self.ids(type="drippers", q="бел"), [303])
        self.assertEqual(self.red.category, self.filters.category)
        self.assertEqual(self.red.category.name, "Pour-over")
        self.assertContains(self.catalogue(q="zzzz"), "Нема производи")

    def test_sort_by_discounted_price_and_filter_available_offers(self):
        Product.objects.filter(pk=301).update(discount=Decimal("75"))
        Product.objects.filter(pk=302).update(stock=0)
        self.assertEqual(self.ids(sort="price_asc"), [301, 302, 303])
        self.assertEqual(self.ids(sort="price_desc"), [303, 302, 301])
        self.assertEqual(self.ids(stock="1"), [301, 303])
        self.assertEqual(self.ids(discount="1", stock="1"), [301])
        for page in [self.catalogue(), self.client.get(reverse("product_detail", args=[301]))]:
            self.assertContains(page, "462,50 ден.")
            self.assertContains(page, "75%")
            self.assertContains(page, "1.850 ден.")

    def test_detail_specs_and_quantity_limit(self):
        response = self.client.get(reverse("product_detail", args=[301]))
        for value in ["Држач V60 · 02", "Керамика", "Црвена", 'max="13"',
                      self.red.description, "За подготовка со методот V60.", "Додај во кошничката"]:
            self.assertContains(response, value)
        self.assertEqual(self.client.post(response.request["PATH_INFO"]).status_code, 405)
        self.assertFalse(CartItem.objects.exists())

    def test_inactive_hidden_and_out_of_stock_disabled(self):
        Product.objects.filter(pk=301).update(active=False)
        Product.objects.filter(pk=302).update(stock=0)
        self.assertNotIn(301, self.ids())
        self.assertEqual(self.client.get(reverse("product_detail", args=[301])).status_code, 404)
        response = self.client.get(reverse("product_detail", args=[302]))
        self.assertContains(response, "Нема на залиха")
        self.assertContains(response, "disabled")
        self.assertContains(self.catalogue(), "Нема на залиха")

    def test_decimal_percentage_boundaries_and_rounding(self):
        for price, percent, result in [
            ("1850", "0", "1850.00"), ("1850", "12.50", "1618.75"),
            ("0.05", "50", "0.03"), ("650", "100", "0.00"),
        ]:
            with self.subTest(percent=percent):
                self.red.price = Decimal(price)
                self.red.discount = Decimal(percent)
                self.red.full_clean()
                self.assertIsInstance(self.red.sale_price(), Decimal)
                self.assertEqual(self.red.sale_price(), Decimal(result))

    def test_discount_above_one_hundred_fails_model_and_database_checks(self):
        self.red.discount = Decimal("100.01")
        with self.assertRaises(ValidationError):
            self.red.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Product.objects.filter(pk=301).update(discount=101)

    def test_realized_orders_are_channel_independent(self):
        for channel in ("web", "Instagram"):
            for status in ("paid", "completed", "cancelled", "unpaid", "pending"):
                order = Order.objects.create(
                    user=User.objects.get(), sales_channel=channel, status=status,
                    total=Decimal("1"), delivery_address="Тест",
                )
                OrderItem.objects.create(
                    order=order, product=self.red, quantity=1, unit_price=Decimal("1")
                )
        self.assertCountEqual(
            Order.objects.realized().values_list("sales_channel", "status"),
            [(c, s) for c in ("web", "Instagram") for s in ("paid", "completed")],
        )


class AccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.password = token_urlsafe(24)
        cls.user = User.objects.create_user("customer@example.test", cls.password)

    def register_data(self):
        return dict(
            email="New@example.test", first_name="Ива", last_name="Тест",
            password1=self.password, password2=self.password, is_staff="on",
            is_superuser="on", role="manager",
        )

    def sign_in(self, **overrides):
        data = dict(email=self.user.email, password=self.password)
        data.update(overrides)
        return self.client.post(reverse("login"), data, follow=True)

    def test_registration_is_customer_only_and_starts_a_session(self):
        response = self.client.post(reverse("register"), self.register_data(), follow=True)
        user = User.objects.get(email="new@example.test")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertTrue(user.check_password(self.password))
        self.assertEqual(int(self.client.session[SESSION_KEY]), user.pk)
        self.assertContains(response, "Профил")

    def test_duplicate_invalid_and_weak_registration(self):
        for overrides, error in [
            ({"email": self.user.email.upper()}, "веќе"),
            ({"email": "x"}, "валидна"),
            ({"password2": "different"}, "совпаѓаат"),
            ({"password1": "short", "password2": "short"}, "Лозинката мора да има најмалку 8 знаци."),
        ]:
            response = self.client.post(reverse("register"), self.register_data() | overrides)
            self.assertContains(response, error)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertEqual(User.objects.count(), 2)

    def test_email_login_for_mixed_case_existing_account(self):
        self.user.email = "Customer@example.test"
        self.user.save(update_fields=["email"])
        self.sign_in(email=self.user.email)
        self.assertEqual(self.client.session.get(SESSION_KEY), str(self.user.pk))

    def test_invalid_phone_does_not_change_profile(self):
        self.sign_in()
        response = self.client.post(reverse("profile"), {
            "first_name": "Ива", "last_name": "Тест", "phone": "xyz",
        })
        self.assertContains(response, "Внеси валиден телефонски број.")
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone, "")

    def test_profile_requires_auth_and_only_edits_current_customer(self):
        url = reverse("profile")
        self.assertRedirects(self.client.get(url), reverse("login") + "?next=" + url)
        self.assertContains(self.sign_in(email=self.user.email.upper()), "Профил")
        data = dict(
            first_name="Мила", last_name="Тест", city="Скопје", phone="070123456",
            address="Тест 2", role="manager", email="changed@example.test", is_staff="on",
        )
        self.assertRedirects(self.client.post(url, data), url)
        self.user.refresh_from_db()
        self.assertEqual(self.user.city, "Скопје")
        self.assertEqual(self.user.email, "customer@example.test")
        self.assertFalse(self.user.is_staff)
        self.assertEqual(self.user.role, User.Role.CUSTOMER)

    def test_invalid_login_is_generic_and_external_next_is_ignored(self):
        for overrides in [{"password": "bad"}, {"email": "unknown@example.test"}]:
            self.assertContains(self.sign_in(**overrides), "Неточна е-пошта или лозинка.")
            self.assertNotIn(SESSION_KEY, self.client.session)
        response = self.sign_in(next="https://example.test/unsafe")
        self.assertEqual(response.wsgi_request.path, reverse("profile"))

    def test_logout_is_post_only_and_csrf_required(self):
        self.sign_in()
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertIn(SESSION_KEY, self.client.session)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("catalogue"))
        self.assertNotIn(SESSION_KEY, self.client.session)
        csrf_client = Client(enforce_csrf_checks=True)
        for name in ["login", "register", "logout"]:
            self.assertEqual(csrf_client.post(reverse(name)).status_code, 403)

    def guest_cart(self):
        session = self.client.session
        cart = Cart.for_guest_session(session)
        session.save()
        CartItem.objects.create(cart=cart, product_id=301, quantity=1)
        return cart

    def add_offer(self, cart):
        offer = Recommendation.objects.create(cart=cart, rule=Compatibility.objects.get())
        offer.accepted = True
        offer.save()
        CartItem.objects.create(cart=cart, product_id=302, quantity=1, recommendation=offer)
        return offer

    def test_login_keeps_guest_recommendation_and_merges_existing_cart(self):
        guest = self.guest_cart()
        offer = self.add_offer(guest)
        account = Cart.objects.create(user=self.user, session_id=token_urlsafe())
        CartItem.objects.create(cart=account, product_id=301, quantity=2)
        CartItem.objects.create(cart=account, product_id=303, quantity=1)
        response = self.sign_in()
        self.assertEqual(self.user.carts.get(status=Cart.Status.OPEN), guest)
        self.assertEqual(guest.items.get(product_id=302).recommendation_id, offer.pk)
        self.assertEqual(guest.items.get(product_id=301).quantity, 3)
        self.assertEqual(guest.items.get(product_id=303).quantity, 1)
        self.assertContains(response, "Кошничка (5)")
        self.assertNotIn(Cart.SESSION_KEY, self.client.session)

    def test_insufficient_stock_and_two_accepted_origins_remain_visible(self):
        guest = self.guest_cart()
        guest_offer = self.add_offer(guest)
        existing = Cart.objects.create(user=self.user, session_id=token_urlsafe())
        CartItem.objects.create(cart=existing, product_id=301, quantity=13)
        other_offer = self.add_offer(existing)
        response = self.sign_in()
        self.assertEqual(guest.items.get(product_id=301).quantity, 13)
        self.assertEqual(existing.items.get(product_id=301).quantity, 1)
        self.assertEqual(guest.items.get(product_id=302).recommendation_id, guest_offer.pk)
        self.assertEqual(existing.items.get(product_id=302).recommendation_id, other_offer.pk)
        self.assertContains(response, "Зачувани производи")
        self.assertContains(response, "Кошничка (14)")

    def test_existing_accepted_line_moves_with_its_reference(self):
        guest = self.guest_cart()
        account = Cart.objects.create(user=self.user, session_id=token_urlsafe())
        CartItem.objects.create(cart=account, product_id=301, quantity=1)
        offer = self.add_offer(account)
        self.sign_in()
        line = guest.items.get(product_id=302)
        line.full_clean()
        self.assertEqual(line.recommendation_id, offer.pk)
        self.assertEqual(line.recommendation.cart, guest)

    def test_guest_product_sold_out_before_login_is_saved(self):
        self.guest_cart()
        Product.objects.filter(pk=301).update(stock=0)
        response = self.sign_in()
        self.assertEqual(self.user.carts.get(status=Cart.Status.SAVED).items.get().quantity, 1)
        self.assertContains(response, "Зачувани производи")
        self.assertContains(response, "Кошничка (0)")

    def test_register_with_lower_stock_keeps_guest_quantities_and_accepted_offer(self):
        guest = self.guest_cart()
        offer = self.add_offer(guest)
        guest.items.filter(product_id=301).update(quantity=5)
        Product.objects.filter(pk=301).update(stock=2)
        Product.objects.filter(pk=302).update(active=False)
        response = self.client.post(reverse("register"), self.register_data(), follow=True)
        owner = response.wsgi_request.user
        self.assertEqual(owner.carts.get(status=Cart.Status.OPEN), guest)
        self.assertEqual(guest.items.get().quantity, 2)
        saved = owner.carts.get(status=Cart.Status.SAVED)
        self.assertEqual(saved.items.get(product_id=301).quantity, 3)
        self.assertEqual(saved.items.get(product_id=302).recommendation_id, offer.pk)
        self.assertTrue(saved.recommendations.get(pk=offer.pk).accepted)
        for line in saved.items.all():
            line.full_clean()
        self.assertContains(response, "Кошничка (2)")
        self.assertContains(response, "Од препорака")

    def test_recommended_guest_line_is_never_split_between_carts(self):
        guest = self.guest_cart()
        offer = self.add_offer(guest)
        guest.items.filter(product_id=302).update(quantity=3)
        Product.objects.filter(pk=302).update(stock=2)
        response = self.sign_in()
        saved = self.user.carts.get(status=Cart.Status.SAVED)
        self.assertEqual(saved.items.get().quantity, 3)
        self.assertEqual(saved.items.get().recommendation_id, offer.pk)
        self.assertFalse(guest.items.filter(product_id=302).exists())
        self.assertContains(response, "Зачувани производи")
