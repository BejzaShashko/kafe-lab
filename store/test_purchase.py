from decimal import Decimal

from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from .models import Cart, CartItem, Order, Payment, Product, Recommendation, Shipment, User


class PurchaseTests(TestCase):
    address = {
        "recipient": "Ана Тест", "phone": "070123456", "address": "Пример 12",
        "city": "Скопје", "postal_code": "1000",
    }

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.customer = User.objects.get()
        cls.staff = User.objects.create_superuser("manager@example.test")

    def add(self, pk=301, quantity=1):
        return self.client.post(reverse("cart_add", args=[pk]), {"quantity": quantity}, follow=True)

    def offer(self, action):
        return self.client.post(reverse("offer", args=[Recommendation.objects.get().pk]),
                                {"action": action}, follow=True)

    def checkout(self):
        page = self.client.post(reverse("checkout"), self.address, follow=True)
        self.assertContains(page, "Симулирано плаќање")
        self.assertFalse(Order.objects.exists())
        return {"action": "approve", "token": page.context["token"]}

    def test_guest_edits_discount_limits_and_removal(self):
        Product.objects.filter(pk=301).update(discount=Decimal("12.50"))
        self.assertContains(self.add(), "Препорака за тебе")
        self.assertFalse(Recommendation.objects.get().accepted)
        self.assertNotContains(self.offer("decline"), "Препорака за тебе")
        self.assertFalse(Recommendation.objects.get().accepted)
        change = reverse("cart_update", args=[301])
        self.client.post(change, {"quantity": 14})
        self.assertEqual(CartItem.objects.get().quantity, 1)
        page = self.client.post(change, {"quantity": 2}, follow=True)
        self.assertContains(page, "3.237,50 ден.")
        self.assertContains(page, "462,50 ден.")
        self.client.post(reverse("cart_remove", args=[301]))
        self.assertFalse(CartItem.objects.exists())

    def test_no_offer_for_missing_rule_existing_or_unavailable_product(self):
        self.add(303)
        Product.objects.filter(pk=302).update(stock=0)
        self.add()
        Product.objects.filter(pk=302).update(stock=2)
        self.add(302)
        self.assertNotContains(self.add(), "Препорака за тебе")
        self.assertFalse(Recommendation.objects.exists())

    def test_acceptance_checks_ownership_and_stock_again(self):
        self.add()
        url = reverse("offer", args=[Recommendation.objects.get().pk])
        Client().post(url, {"action": "accept"})
        self.assertFalse(Recommendation.objects.get().accepted)
        Product.objects.filter(pk=302).update(stock=0)
        self.offer("accept")
        self.assertFalse(Recommendation.objects.get().accepted)
        self.assertEqual(CartItem.objects.count(), 1)

    def test_guest_offer_login_decline_retry_purchase_and_owner_only_delivery(self):
        self.add()
        self.assertContains(self.offer("accept"), "2.500 ден.")
        offer = Recommendation.objects.get()
        self.assertTrue(offer.accepted)
        self.assertEqual(CartItem.objects.get(product_id=302).recommendation, offer)
        self.assertRedirects(self.client.get(reverse("checkout")), "/login/?next=/checkout/")
        self.assertEqual(self.client.post(reverse("payment")).status_code, 302)
        self.client.force_login(self.customer)
        self.assertContains(self.client.post(reverse("checkout"), {}), "задолжително")
        data = self.checkout()
        self.client.post(reverse("payment"), data | {"action": "decline"})
        self.assertFalse(Order.objects.exists() or Payment.objects.exists() or Shipment.objects.exists())
        self.assertEqual(Product.objects.get(pk=301).stock, 13)
        page = self.client.post(reverse("payment"), data, follow=True)
        self.assertContains(page, "Следење на достава")
        self.assertContains(page, "Кошничка (0)")
        self.client.post(reverse("payment"), data)
        order = Order.objects.get()
        self.assertEqual(order.total, Decimal("2500"))
        self.assertEqual(order.items.get(product_id=302).recommendation, offer)
        self.assertEqual(order.cart.status, Cart.Status.CONVERTED)
        self.assertEqual(order.payment.status, Payment.Status.SUCCESSFUL)
        self.assertEqual(order.shipment.phone, self.address["phone"])
        self.assertIn("1000", order.delivery_address)
        self.assertEqual(Product.objects.get(pk=301).stock, 12)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("delivery", args=[order.pk])).status_code, 404)

    def test_changed_stock_or_price_invalidates_payment(self):
        self.client.force_login(self.customer)
        self.add(303)
        for change in [{"price": Decimal("1900")}, {"stock": 0}]:
            data = self.checkout()
            Product.objects.filter(pk=303).update(**change)
            self.client.post(reverse("payment"), data)
            self.assertFalse(Order.objects.exists() or Shipment.objects.exists())
            self.assertTrue(CartItem.objects.exists())

    def test_staff_tracking_and_report_totals(self):
        self.client.force_login(self.customer)
        self.add()
        self.offer("accept")
        self.client.post(reverse("payment"), self.checkout())
        self.assertEqual(self.client.get(reverse("reports")).status_code, 302)
        self.client.force_login(self.staff)
        url = reverse("admin:store_shipment_changelist")
        shipment = Shipment.objects.get()
        for status in ("prepared", "handed_over", "in_transit", "delivered"):
            self.client.post(url, {"action": "advance", "_selected_action": shipment.pk})
            shipment.refresh_from_db()
            self.assertEqual(shipment.status, status)
        self.assertEqual(shipment.order.status, "completed")
        self.assertIsNotNone(shipment.order.processed_at)
        report = self.client.get(reverse("reports"))
        self.assertContains(report, "2.500 ден.")
        self.assertContains(report, "650 ден.")
        self.assertContains(report, "100%")

    def test_failed_delivery_requires_a_retry_and_third_failure_cancels(self):
        self.client.force_login(self.customer)
        self.add(303)
        self.client.post(reverse("payment"), self.checkout())
        self.client.force_login(self.staff)
        shipment = Shipment.objects.get()
        url = reverse("admin:store_shipment_changelist")
        actions = ["advance"] * 3 + [
            "failed_attempt", "failed_attempt", "advance", "failed_attempt",
            "advance", "failed_attempt", "advance",
        ]
        for action in actions:
            self.client.post(url, {"action": action, "_selected_action": shipment.pk})
        shipment.refresh_from_db()
        self.assertEqual(shipment.attempt_count, 3)
        self.assertEqual(shipment.status, Shipment.Status.CANCELLED)
        self.assertEqual(shipment.order.status, "cancelled")
        self.assertFalse(Order.objects.realized().exists())
        self.client.force_login(self.customer)
        page = self.client.get(reverse("delivery", args=[shipment.order_id]))
        self.assertContains(page, "откажана по три неуспешни обиди")
