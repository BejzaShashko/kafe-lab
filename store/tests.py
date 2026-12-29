from decimal import Decimal
from io import StringIO
from secrets import token_urlsafe

from django.apps import apps
from django.contrib.auth import authenticate, get_user_model, login
from django.contrib.sessions.backends.db import SessionStore
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.db.models import CompositePrimaryKey, DecimalField
from django.test import RequestFactory, SimpleTestCase, TestCase, TransactionTestCase
from django.utils import timezone

from . import models as m


class SchemaTests(SimpleTestCase):
    def test_eleven_entities_and_one_auth_model(self):
        self.assertCountEqual(
            [model.__name__ for model in apps.get_app_config("store").get_models()],
            [
                "User", "Category", "Product", "Compatibility", "Recommendation",
                "Cart", "CartItem", "Order", "OrderItem", "Payment", "Shipment",
            ],
        )
        self.assertIs(get_user_model(), m.User)
        self.assertEqual(m.User.USERNAME_FIELD, "email")
        self.assertIsInstance(m.CartItem._meta.pk, CompositePrimaryKey)
        self.assertEqual(m.CartItem._meta.pk.columns, ("cart_id", "product_id"))

    def test_money_fields_are_decimal(self):
        for model, field in [
            (m.Product, "price"), (m.Product, "discount"), (m.Order, "total"),
            (m.OrderItem, "unit_price"), (m.Payment, "amount"),
        ]:
            self.assertIsInstance(model._meta.get_field(field), DecimalField)


class StoreTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = m.User.objects.create_user(email="customer@example.test")
        cls.category = m.Category.objects.create(name="Pour-over")
        cls.base = m.Product.objects.create(
            name="Држач", price=Decimal("1850"), stock=13, category=cls.category
        )
        cls.filters = m.Product.objects.create(
            name="Филтри", price=Decimal("650"), stock=10, category=cls.category
        )
        cls.rule = m.Compatibility.objects.create(
            base_product=cls.base, complementary_product=cls.filters,
            relationship_type="V60 02", priority=1,
        )

    def setUp(self):
        self.session = SessionStore()
        self.cart = m.Cart.for_guest_session(self.session)
        m.CartItem.objects.create(cart=self.cart, product=self.base, quantity=1)

    def show(self):
        return m.Recommendation.objects.create(cart=self.cart, rule=self.rule)

    def accept(self):
        recommendation = self.show()
        recommendation.accepted = True
        recommendation.save()
        m.CartItem.objects.create(
            cart=self.cart, product=self.filters, recommendation=recommendation, quantity=1
        )
        return recommendation

    def make_order(self):
        self.cart.user = self.customer
        self.cart.save()
        order = m.Order.objects.create(
            user=self.customer, cart=self.cart, total=Decimal("1850.00"),
            delivery_address="Тест 1", sales_channel="web", status="pending",
        )
        m.OrderItem.objects.create(
            order=order, product=self.base, quantity=1, unit_price=self.base.price
        )
        return order

    def test_auth_profile_unique_email_and_password_hash(self):
        password = token_urlsafe()
        user = m.User.objects.create_user(
            email="ana@example.test", password=password, first_name="Ана",
            last_name="Тест", phone="07X XXX XXX", address="Тест 2", city="Скопје",
        )
        self.assertNotEqual(user.password, password)
        self.assertEqual(authenticate(email=user.email, password=password), user)
        self.assertEqual(user.role, m.User.Role.CUSTOMER)
        self.assertFalse(user.is_staff)
        self.assertTrue(timezone.is_aware(user.date_joined))
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.User.objects.create_user(email=user.email)

    def test_superuser_is_created_through_django(self):
        manager = m.User.objects.create_superuser("admin@example.test", token_urlsafe())
        self.assertTrue(manager.is_superuser and manager.is_staff)
        self.assertEqual(manager.role, m.User.Role.MANAGER)

    def test_rule_is_directed_and_cannot_target_itself(self):
        self.assertEqual(self.base.compatibility_rules.get(), self.rule)
        self.assertFalse(self.filters.compatibility_rules.exists())
        self.rule.complementary_product = self.base
        with self.assertRaises(ValidationError):
            self.rule.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Compatibility.objects.filter(pk=self.rule.pk).update(
                complementary_product=self.base
            )

    def test_guest_isolation_and_composite_key(self):
        self.assertIsNone(self.cart.user_id)
        self.assertEqual(m.Cart.for_guest_session(self.session), self.cart)
        self.assertNotEqual(m.Cart.for_guest_session(SessionStore()), self.cart)
        self.assertEqual(self.cart.items.get().pk, (self.cart.pk, self.base.pk))
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.CartItem.objects.create(cart=self.cart, product=self.base, quantity=2)
        with self.assertRaises(ValidationError):
            m.Cart(session_id="").full_clean()

    def test_display_does_not_imply_acceptance_or_a_cart_line(self):
        recommendation = self.show()
        self.assertFalse(recommendation.accepted)
        self.assertTrue(timezone.is_aware(recommendation.displayed_at))
        self.assertEqual(self.cart.items.count(), 1)
        self.assertEqual(recommendation.rule, self.rule)
        with self.assertRaises(ValidationError):
            m.CartItem.objects.create(
                cart=self.cart, product=self.filters, recommendation=recommendation, quantity=1
            )

    def test_unavailable_or_already_present_complement_is_ineligible(self):
        self.filters.stock = 0
        self.filters.save()
        with self.assertRaises(ValidationError):
            self.show()
        self.filters.stock = 3
        self.filters.save()
        m.CartItem.objects.create(cart=self.cart, product=self.filters, quantity=1)
        with self.assertRaises(ValidationError):
            self.show()

    def test_display_requires_a_base_product_in_this_cart(self):
        other = m.Cart.for_guest_session(SessionStore())
        with self.assertRaises(ValidationError):
            m.Recommendation.objects.create(cart=other, rule=self.rule)

    def test_cart_line_requires_active_product_and_sufficient_stock(self):
        with self.assertRaises(ValidationError):
            m.CartItem.objects.create(cart=self.cart, product=self.filters, quantity=11)
        self.filters.active = False
        self.filters.save()
        with self.assertRaises(ValidationError):
            m.CartItem.objects.create(cart=self.cart, product=self.filters, quantity=1)

    def test_acceptance_rechecks_stock_and_keeps_unaccepted_display(self):
        recommendation = self.show()
        m.Product.objects.filter(pk=self.filters.pk).update(stock=0)
        recommendation.accepted = True
        with self.assertRaises(ValidationError):
            recommendation.save()
        recommendation.refresh_from_db()
        self.assertFalse(recommendation.accepted)
        self.assertEqual(self.cart.items.count(), 1)

    def test_used_rule_preserves_product_pair_for_reports(self):
        self.show()
        self.rule.base_product, self.rule.complementary_product = self.filters, self.base
        with self.assertRaises(ValidationError):
            self.rule.save()
        self.rule.refresh_from_db()
        self.rule.priority = 2
        self.rule.save()

    def test_order_cannot_be_reassigned_to_a_different_cart_after_attribution(self):
        recommendation = self.accept()
        order = self.make_order()
        m.OrderItem.objects.create(
            order=order, product=self.filters, quantity=1, unit_price=self.filters.price,
            recommendation=recommendation,
        )
        order.cart = None
        with self.assertRaises(ValidationError):
            order.save()

    def test_payment_amount_must_equal_order_value(self):
        order = self.make_order()
        with self.assertRaises(ValidationError):
            m.Payment.objects.create(order=order, amount=Decimal("0.01"))

    def test_unrelated_existing_account_cart_is_preserved_on_login(self):
        existing = m.Cart.objects.create(user=self.customer, session_id=token_urlsafe())
        request = RequestFactory().get("/")
        request.session = self.session
        login(request, self.customer)
        self.assertCountEqual(self.customer.carts.all(), [existing, self.cart])

    def test_login_keeps_guest_items_and_recommendation_after_session_rotation(self):
        recommendation = self.accept()
        request = RequestFactory().get("/")
        request.session = self.session
        request.session.save()
        old_key = request.session.session_key
        login(request, self.customer)
        self.cart.refresh_from_db()
        self.assertNotEqual(old_key, request.session.session_key)
        self.assertEqual(self.cart.user, self.customer)
        self.assertEqual(self.cart.items.count(), 2)
        self.assertEqual(self.cart.items.get(product=self.filters).recommendation, recommendation)
        self.assertTrue(self.cart.recommendations.get().accepted)

    def test_login_cannot_claim_another_customers_cart(self):
        other = m.User.objects.create_user("other@example.test")
        self.cart.user = other
        self.cart.save()
        request = RequestFactory().get("/")
        request.session = self.session
        login(request, self.customer)
        self.cart.refresh_from_db()
        self.assertEqual(self.cart.user, other)

    def test_recommendation_cannot_cross_cart_or_product(self):
        recommendation = self.accept()
        other = m.Cart.for_guest_session(SessionStore())
        with self.assertRaises(ValidationError):
            m.CartItem.objects.create(
                cart=other, product=self.filters, quantity=1, recommendation=recommendation
            )
        line = self.cart.items.get(product=self.base)
        line.recommendation = recommendation
        with self.assertRaises(ValidationError):
            line.save()

    def test_invalid_quantities_prices_and_stock(self):
        for field, value in [
            ("price", Decimal("-1")), ("price", Decimal("1.001")),
            ("discount", Decimal("-0.01")), ("stock", -1),
        ]:
            with self.subTest(field=field), self.assertRaises(ValidationError):
                product = m.Product.objects.get(pk=self.base.pk)
                setattr(product, field, value)
                product.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.CartItem.objects.filter(cart=self.cart).update(quantity=0)
        with self.assertRaises(ValidationError):
            m.CartItem(cart=self.cart, product=self.filters, quantity=0).full_clean()

    def test_order_carries_recommendation_and_historical_prices(self):
        recommendation = self.accept()
        order = self.make_order()
        line = m.OrderItem.objects.create(
            order=order, product=self.filters, quantity=1, unit_price=Decimal("650.00"),
            recommendation=recommendation,
        )
        self.filters.price = Decimal("700")
        self.filters.save()
        self.assertEqual(line.subtotal(), Decimal("650.00"))
        order.total = order.calculate_total()
        order.processed_at = timezone.now()
        order.save()
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("2500.00"))
        self.assertEqual(order.items.get(product=self.filters).recommendation, recommendation)
        self.assertTrue(timezone.is_aware(order.created_at))
        self.assertGreaterEqual(order.processed_at, order.created_at)
        self.assertEqual(order.sales_channel, "web")
        self.assertEqual(order.cart, self.cart)

    def test_non_web_order_without_cart_and_fractional_amounts(self):
        order = m.Order.objects.create(
            user=self.customer, delivery_address="Тест 3", sales_channel="Instagram",
            status="paid", total=Decimal("1.05"),
        )
        line = m.OrderItem.objects.create(
            order=order, product=self.base, quantity=3, unit_price=Decimal("0.35")
        )
        self.assertEqual(line.subtotal(), Decimal("1.05"))
        self.assertIsNone(order.cart)
        line.recommendation = self.accept()
        with self.assertRaises(ValidationError):
            line.save()

    def test_order_requires_owner_and_each_cart_converts_once(self):
        data = dict(
            cart=self.cart, delivery_address="Тест 4", sales_channel="web",
            status="pending", total=Decimal("1850.00"),
        )
        with self.assertRaises(ValidationError):
            m.Order.objects.create(**data)
        with self.assertRaises(ValidationError):
            m.Order.objects.create(user=self.customer, **data)
        order = self.make_order()
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Order.objects.create(user=self.customer, **data)
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Order.objects.filter(pk=order.pk).update(
                processed_at=order.created_at - timezone.timedelta(seconds=1)
            )

    def test_cardinality_and_successful_payment_before_shipment(self):
        order = self.make_order()
        shipping = dict(order=order, delivery_address="Тест 1", phone="07X XXX XXX")
        with self.assertRaises(ValidationError):
            m.Shipment.objects.create(**shipping)
        payment = m.Payment.objects.create(
            order=order, amount=order.total, status=m.Payment.Status.FAILED
        )
        with self.assertRaises(ValidationError):
            m.Shipment.objects.create(**shipping)
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Payment.objects.create(order=order, amount=order.total)
        payment.provider_reference = "DEMO-ONLY"
        payment.status = m.Payment.Status.SUCCESSFUL
        payment.paid_at = timezone.now()
        payment.save()
        shipment = m.Shipment.objects.create(**shipping)
        # The failed duplicate insert left an unsaved reverse relation in memory.
        order.refresh_from_db()
        self.assertEqual(order.payment.provider_reference, "DEMO-ONLY")
        self.assertEqual(shipment.attempt_count, 0)
        self.assertEqual(shipment.status, m.Shipment.Status.CREATED)
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Shipment.objects.create(**shipping)
        for count in range(1, 4):
            shipment.status = m.Shipment.Status.IN_TRANSIT
            shipment.record_failed_attempt()
            shipment.save()
            shipment.refresh_from_db()
            self.assertEqual(shipment.attempt_count, count)
            expected = m.Shipment.Status.FAILED if count < 3 else m.Shipment.Status.CANCELLED
            self.assertEqual(shipment.status, expected)
        with self.assertRaises(ValidationError):
            shipment.record_failed_attempt()
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Shipment.objects.filter(pk=shipment.pk).update(attempt_count=4)


class OrderCardinalityTests(TransactionTestCase):
    def test_order_requires_a_line_at_commit_and_cannot_lose_its_last_line(self):
        customer = m.User.objects.create_user("test@example.test")
        product = m.Product.objects.create(
            category=m.Category.objects.create(name="Pour-over"),
            name="Држач", price=Decimal("1850"),
        )
        data = dict(
            user=customer, delivery_address="Тест", sales_channel="Instagram",
            status="paid", total=product.price,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Order.objects.create(**data)
        with transaction.atomic():
            order = m.Order.objects.create(**data)
            line = m.OrderItem.objects.create(
                order=order, product=product, quantity=1, unit_price=product.price
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            line.delete()
        self.assertEqual(order.items.count(), 1)
        order.delete()


class DemoCommandTests(TestCase):
    def seed(self):
        call_command("seed_demo", stdout=StringIO())

    def test_repeatable_seed_and_no_sales_or_login_credentials(self):
        self.seed()
        self.seed()
        self.assertEqual(m.Category.objects.get().name, "Pour-over")
        self.assertEqual(m.Product.objects.count(), 3)
        red = m.Product.objects.get(pk=301)
        filters = m.Product.objects.get(pk=302)
        self.assertEqual((red.price, red.discount, red.stock), (Decimal("1850"), 0, 13))
        self.assertEqual(filters.price, Decimal("650"))
        self.assertEqual(red.price + filters.price, Decimal("2500"))
        self.assertTrue(m.Product.objects.filter(name__icontains="бел").exists())
        rule = m.Compatibility.objects.get()
        self.assertEqual((rule.base_product, rule.complementary_product), (red, filters))
        customer = m.User.objects.get()
        self.assertFalse(customer.has_usable_password())
        self.assertFalse(customer.is_staff)
        self.assertFalse(m.Order.objects.exists() or m.Recommendation.objects.exists())
        self.assertGreater(
            m.Product.objects.create(category=red.category, name="Тест", price=red.price).pk,
            303,
        )

    def test_repeat_does_not_restock_or_overwrite(self):
        self.seed()
        m.Product.objects.filter(pk=301).update(stock=2)
        self.seed()
        self.assertEqual(m.Product.objects.get(pk=301).stock, 2)

    def test_conflicting_id_rolls_back_entire_seed(self):
        category = m.Category.objects.create(name="Друга")
        m.Product.objects.create(
            pk=302, category=category, name="Друг производ", price=Decimal("0.50")
        )
        with self.assertRaisesRegex(CommandError, "Product ID 302"):
            self.seed()
        self.assertEqual(m.Product.objects.get().name, "Друг производ")
        self.assertEqual(m.Category.objects.count(), 1)
        self.assertFalse(m.User.objects.exists())
