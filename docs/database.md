# Database model

The database is implemented using PostgreSQL and Django ORM,
following the logical data model from Homework 2.

## Entity mapping

The following table maps the 11 entities and 72 attributes
from the ER diagram to their Django equivalents.

| Entity | Django model | Attributes |
|---|---|---|
| Корисник | User | id, first_name, last_name, email, password, phone, address, city, role, date_joined |
| Категорија | Category | id, name, description |
| Производ | Product | id, category_id, name, description, price, discount, stock, active |
| Компатибилност | Compatibility | id, base_product_id, complementary_product_id, relationship_type, priority |
| Препорака | Recommendation | id, rule_id, cart_id, displayed_at, accepted |
| Кошничка | Cart | id, user_id, session_id, created_at, status |
| СтавкаКошничка | CartItem | cart_id, product_id, recommendation_id, quantity |
| Нарачка | Order | id, user_id, cart_id, created_at, processed_at, sales_channel, status, total, delivery_address |
| СтавкаНарачка | OrderItem | id, order_id, product_id, recommendation_id, quantity, unit_price |
| Плаќање | Payment | id, order_id, method, amount, status, provider_reference, paid_at |
| Испорака | Shipment | id, order_id, delivery_address, phone, courier_service, tracking_number, status, attempt_count, shipped_at, delivered_at |

The complete ER diagram is available in [erd.mmd](erd.mmd).

## Implementation details

### Users

The User model extends Django's AbstractUser and uses a unique
email address for authentication. Password hashing and permissions
are handled by Django.

### Shopping cart

A shopping cart can belong to a registered customer or a guest
session. After login, the guest cart is associated with the
customer's account.

CartItem uses a composite primary key consisting of cart_id
and product_id. This prevents duplicate entries for the same
product in a cart.

When carts are merged, quantities are limited by available stock.
Items that cannot be merged are saved separately.

### Products and prices

Product prices are stored as decimal values in MKD.
Discounts are expressed as percentages between 0 and 100.

The unit price is stored in OrderItem to preserve the original
purchase price when product prices change.

### Recommendations

The Compatibility model defines directed relationships between
products. If several rules are applicable, the rule with the
lowest priority value is selected, followed by the lowest ID.

Each displayed recommendation is recorded with its display time,
associated cart, compatibility rule and acceptance status.

When a recommended product is purchased, the recommendation
reference is preserved in OrderItem. This allows the system to
measure additional sales generated through recommendations.

### Orders and payments

Each order belongs to a registered customer and contains at
least one order item. The minimum number of items is enforced
through a PostgreSQL constraint trigger.

An order can have at most one payment and one shipment.

In the prototype, a successful simulated payment creates the
order, order items, payment and shipment within a single
database transaction. Product stock is updated accordingly.

### Delivery

A shipment requires a successful payment. Its status and number
of unsuccessful delivery attempts are recorded.

After three unsuccessful attempts, the shipment and the
corresponding order are cancelled through the administration
interface.

## Data used for business reports

| Report | Data |
|---|---|
| Online sales participation | Order.sales_channel, status, created_at |
| Average processing time | Order.created_at, processed_at |
| Average order value | Order.total, status, created_at |
| Recommendation effectiveness | Recommendation.displayed_at, accepted, rule_id, OrderItem.recommendation_id, quantity, unit_price, Order.status |

Paid and completed orders are included in realized sales.
Recommendation displays and acceptances are recorded
independently of completed purchases.

The report calculations are described in [reports.md](reports.md).

## Sample data

The `seed_demo` command initializes the following products.

| ID | Product | Price (MKD) | Initial stock |
|---|---|---|---|
| 301 | Red Hario V60 02 | 1,850 | 13 |
| 302 | Hario V60 02 paper filters (100 pieces) | 650 | 10 |
| 303 | White Hario V60 02 | 1,850 | 5 |

A compatibility rule connects product 301 with product 302.
Accepting the recommendation results in a total of 2,500 MKD
for one dripper and one pack of filters.

The initial stock quantities are used for demonstration purposes.
Orders and report measurements are generated through application
usage.