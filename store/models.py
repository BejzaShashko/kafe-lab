"""KAFE LAB persistence model. See docs/database.md for the ERD mapping."""

from decimal import ROUND_HALF_UP, Decimal
from secrets import token_urlsafe

from django.conf import settings
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class UserManager(BaseUserManager):
    def get_by_natural_key(self, username):
        # Accounts created before the storefront may have mixed-case addresses.
        try:
            return self.get(email__iexact=username)
        except self.model.MultipleObjectsReturned:
            return self.get(email=username)

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Потребна е е-пошта.")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.full_clean(validate_unique=False)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", self.model.Role.MANAGER)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Superusers require is_staff and is_superuser.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Купувач"
        MANAGER = "manager", "Управител"

    username = None
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=32, blank=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    role = models.CharField(max_length=16, choices=Role, default=Role.CUSTOMER)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()


class StoreModel(models.Model):
    """Validate fields and cross-table rules on ordinary ORM saves."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        # Let the database arbitrate uniqueness and checks, including races.
        self.full_clean(validate_unique=False, validate_constraints=False)
        return super().save(*args, **kwargs)


def money(**kwargs):
    return models.DecimalField(
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0"))],
        **kwargs,
    )


class Category(StoreModel):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Product(StoreModel):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = money()
    discount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    stock = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(price__gte=0), name="product_price_nonnegative"),
            models.CheckConstraint(
                condition=Q(discount__gte=0), name="product_discount_nonnegative"
            ),
            models.CheckConstraint(condition=Q(discount__lte=100), name="product_discount_max"),
        ]

    def sale_price(self):
        amount = self.price * (Decimal("100") - self.discount) / Decimal("100")
        return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def __str__(self):
        return self.name


class Compatibility(StoreModel):
    base_product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="compatibility_rules"
    )
    complementary_product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="complementary_rules"
    )
    relationship_type = models.CharField(max_length=120)
    priority = models.IntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(base_product=F("complementary_product")),
                name="compatibility_distinct_products",
            )
        ]

    def clean(self):
        if self.base_product_id and self.base_product_id == self.complementary_product_id:
            raise ValidationError("Производот не може да се препорача самиот себеси.")
        if self.pk and self.recommendations.exists():
            original = Compatibility.objects.get(pk=self.pk)
            if (self.base_product_id, self.complementary_product_id) != (
                original.base_product_id, original.complementary_product_id
            ):
                raise ValidationError("Користено правило мора да го задржи парот производи.")


class Cart(StoreModel):
    class Status(models.TextChoices):
        OPEN = "open", "Отворена"
        SAVED = "saved", "Зачувана"
        CONVERTED = "converted", "Претворена"

    SESSION_KEY = "kafe_lab_guest_cart"
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.PROTECT, related_name="carts",
    )
    session_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=16, choices=Status, default=Status.OPEN)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(session_id=""), name="cart_session_required"),
            models.UniqueConstraint(
                fields=["session_id"], condition=Q(user__isnull=True, status="open"),
                name="one_open_guest_cart_per_session",
            ),
        ]

    @classmethod
    def for_guest_session(cls, session):
        # Django rotates the session key at login but retains this opaque token.
        if cls.SESSION_KEY not in session:
            session[cls.SESSION_KEY] = token_urlsafe(32)
        cart, _ = cls.objects.get_or_create(
            session_id=session[cls.SESSION_KEY], user=None, status=cls.Status.OPEN
        )
        return cart


class Recommendation(StoreModel):
    rule = models.ForeignKey(
        Compatibility, on_delete=models.PROTECT, related_name="recommendations"
    )
    cart = models.ForeignKey(Cart, on_delete=models.PROTECT, related_name="recommendations")
    displayed_at = models.DateTimeField(default=timezone.now, db_index=True)
    accepted = models.BooleanField(default=False)

    def clean(self):
        if not self._state.adding:
            previous = Recommendation.objects.get(pk=self.pk)
            if (self.rule_id, self.cart_id) != (previous.rule_id, previous.cart_id):
                raise ValidationError("Не може да се смени потеклото на препораката.")
            if previous.accepted and not self.accepted:
                raise ValidationError("Прифатената препорака се зачувува за извештаите.")
            if self.accepted == previous.accepted:
                return

        # A new display and a later acceptance both require current eligibility.
        if not self.rule_id or not self.cart_id:
            return
        rule = Compatibility.objects.filter(pk=self.rule_id).first()
        if not rule:
            return  # The foreign key validator reports the missing rule.
        lines = CartItem.objects.filter(cart_id=self.cart_id)
        if not lines.filter(product_id=rule.base_product_id).exists():
            raise ValidationError("Основниот производ недостига во кошничката.")
        if lines.filter(product_id=rule.complementary_product_id).exists():
            raise ValidationError("Производот е веќе во кошничката.")
        if not Product.objects.filter(
            pk=rule.complementary_product_id, active=True, stock__gt=0
        ).exists():
            raise ValidationError("Производот не е достапен.")


def validate_origin(recommendation_id, cart_id, product_id):
    if recommendation_id is None:
        return
    if not Recommendation.objects.filter(
        pk=recommendation_id, cart_id=cart_id, accepted=True,
        rule__complementary_product_id=product_id,
    ).exists():
        raise ValidationError(
            {"recommendation": "Потребна е прифатена препорака за оваа кошничка и производ."}
        )


class CartItem(StoreModel):
    pk = models.CompositePrimaryKey("cart_id", "product_id")
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="cart_items")
    recommendation = models.ForeignKey(
        Recommendation, on_delete=models.PROTECT, related_name="cart_items",
        null=True, blank=True,
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="cart_quantity_positive")
        ]

    def clean(self):
        validate_origin(self.recommendation_id, self.cart_id, self.product_id)
        if self.product_id and isinstance(self.quantity, int):
            available = Product.objects.filter(
                pk=self.product_id, active=True, stock__gte=self.quantity
            ).exists()
            # Saved lines retain the customer's request even after a stock change.
            if not available and not Cart.objects.filter(
                pk=self.cart_id, status=Cart.Status.SAVED
            ).exists():
                raise ValidationError({"quantity": "Избраната количина не е достапна."})


class OrderQuerySet(models.QuerySet):
    def realized(self):
        return self.filter(status__in=("paid", "completed"))


class Order(StoreModel):
    objects = OrderQuerySet.as_manager()
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders"
    )
    cart = models.OneToOneField(
        Cart, on_delete=models.PROTECT, related_name="order", null=True, blank=True
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    sales_channel = models.CharField(max_length=64)
    status = models.CharField(max_length=64)
    total = money()
    delivery_address = models.TextField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(total__gte=0), name="order_total_nonnegative"),
            models.CheckConstraint(
                condition=Q(processed_at__isnull=True) | Q(processed_at__gte=F("created_at")),
                name="order_processing_chronological",
            ),
        ]

    def clean(self):
        if self.cart_id and not Cart.objects.filter(
            pk=self.cart_id, user_id=self.user_id, user__isnull=False
        ).exists():
            raise ValidationError({"cart": "Кошничката мора да му припаѓа на купувачот."})
        if self.pk and self.items.filter(recommendation__isnull=False).exclude(
            recommendation__cart_id=self.cart_id
        ).exists():
            raise ValidationError({"cart": "Кошничката не одговара на препораките во нарачката."})

    def calculate_total(self):
        return sum((line.subtotal() for line in self.items.all()), Decimal("0.00"))


class OrderItem(StoreModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_items")
    recommendation = models.ForeignKey(
        Recommendation, on_delete=models.PROTECT, related_name="order_items",
        null=True, blank=True,
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = money()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="order_quantity_positive"),
            models.CheckConstraint(
                condition=Q(unit_price__gte=0), name="order_unit_price_nonnegative"
            ),
        ]

    def clean(self):
        if self.recommendation_id:
            cart_id = Order.objects.filter(pk=self.order_id).values_list("cart_id", flat=True).first()
            validate_origin(self.recommendation_id, cart_id, self.product_id)

    def subtotal(self):
        return self.quantity * self.unit_price


class Payment(StoreModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Во тек"
        SUCCESSFUL = "successful", "Успешно"
        FAILED = "failed", "Неуспешно"

    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="payment")
    method = models.CharField(max_length=16, choices=[("card", "Картичка")], default="card")
    amount = money()
    status = models.CharField(max_length=16, choices=Status, default=Status.PENDING)
    provider_reference = models.CharField(max_length=128, null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gte=0), name="payment_amount_nonnegative")
        ]

    def clean(self):
        if self.order_id and not Order.objects.filter(pk=self.order_id, total=self.amount).exists():
            raise ValidationError({"amount": "Износот мора да одговара на нарачката."})


class Shipment(StoreModel):
    class Status(models.TextChoices):
        CREATED = "created", "Создадена"
        PREPARED = "prepared", "Подготвена"
        HANDED_OVER = "handed_over", "Предадена на курир"
        IN_TRANSIT = "in_transit", "Во достава"
        FAILED = "failed", "Неуспешна достава"
        DELIVERED = "delivered", "Доставена"
        CANCELLED = "cancelled", "Откажана"

    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="shipment")
    delivery_address = models.TextField()
    phone = models.CharField(max_length=32)
    courier_service = models.CharField(max_length=120, blank=True)
    tracking_number = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=16, choices=Status, default=Status.CREATED)
    attempt_count = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(3)])
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(attempt_count=3, status="cancelled")
                    | (Q(attempt_count__lt=3) & ~Q(status="cancelled"))
                ),
                name="shipment_cancelled_on_third_failure",
            ),
            models.CheckConstraint(
                condition=~Q(status="failed") | Q(attempt_count__gt=0),
                name="failed_shipment_has_attempt",
            ),
            models.CheckConstraint(
                condition=Q(delivered_at__isnull=True) | Q(delivered_at__gte=F("shipped_at")),
                name="shipment_dates_chronological",
            ),
        ]

    def clean(self):
        if self.order_id and not Payment.objects.filter(
            order_id=self.order_id, status=Payment.Status.SUCCESSFUL
        ).exists():
            raise ValidationError({"order": "Потребно е успешно плаќање пред испорака."})

    def record_failed_attempt(self):
        """Apply one failed attempt in memory. Caller persists the state together."""
        if self.status != self.Status.IN_TRANSIT or self.attempt_count >= 3:
            raise ValidationError("Пратката не е во достава.")
        self.attempt_count += 1
        self.status = self.Status.CANCELLED if self.attempt_count == 3 else self.Status.FAILED
