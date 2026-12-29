"""Fictitious catalogue and customer data only. Never seed report measurements."""

from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import connection, transaction

from store.models import Category, Compatibility, Product, User


# Only the red dripper's stock was specified. The other counts are demo quantities.
PRODUCTS = (
    (301, "Hario V60 02 – црвен држач", "Керамички држач за рачно филтрирање кафе.",
     Decimal("1850.00"), 13),
    (302, "Hario V60 02 – хартиени филтри", "Пакување од 100 хартиени филтри.",
     Decimal("650.00"), 10),
    (303, "Hario V60 02 – бел држач", "Бел држач за рачно филтрирање кафе.",
     Decimal("1850.00"), 5),
)


class Command(BaseCommand):
    help = "Add the fictional KAFE LAB catalogue and customer without overwriting changes."

    @transaction.atomic
    def handle(self, *args, **options):
        category, _ = Category.objects.get_or_create(name="Pour-over")
        created_count = 0
        for product_id, name, description, price, stock in PRODUCTS:
            product, created = Product.objects.get_or_create(
                pk=product_id,
                defaults={
                    "category": category,
                    "name": name,
                    "description": description,
                    "price": price,
                    "discount": Decimal("0.00"),
                    "stock": stock,
                },
            )
            if product.name != name or product.category_id != category.pk:
                raise CommandError(f"Product ID {product_id} belongs to another product.")
            created_count += int(created)

        Compatibility.objects.get_or_create(
            base_product_id=301,
            complementary_product_id=302,
            relationship_type="Hario V60 02",
            defaults={"priority": 1},
        )
        email = "ana@example.test"
        if not User.objects.filter(email=email).exists():
            User.objects.create_user(
                email=email,
                first_name="Ана",
                last_name="Петрова",
                phone="07X XXX XXX",
                address="ул. Пример 12",
                city="Скопје",
            )

        # Explicit product IDs bypass PostgreSQL's auto-increment sequence.
        if created_count:
            with connection.cursor() as cursor:
                for statement in connection.ops.sequence_reset_sql(no_style(), [Product]):
                    cursor.execute(statement)
        self.stdout.write(f"Fictional demo initialized. New products: {created_count}.")
