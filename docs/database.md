# PostgreSQL model mapping

The [Homework 2 ERD](erd.mmd) is the logical source. The [UML diagram](class-diagram.puml) describes selected properties and behavior. The [models](../store/models.py) implement eleven persistent entities. The abstract validation base creates no table. [Migrations](../store/migrations/) 0001 and 0002 create the schema and enforce the order line minimum. Phase 3 migration 0003 adds the maximum percentage check and the saved cart status choice. It adds no tables or columns.

## Attribute mapping

Fields below follow the order of the 72 attributes in the ERD. Django creates `id` as a big integer primary key except on the composite cart line. A field ending in `_id` is the database column of the corresponding Django relation.

| ERD | Django model | Columns in ERD order |
| --- | --- | --- |
| Корисник | User | `id`, `first_name`, `last_name`, `email`, `password`, `phone`, `address`, `city`, `role`, `date_joined` |
| Категорија | Category | `id`, `name`, `description` |
| Производ | Product | `id`, `category_id`, `name`, `description`, `price`, `discount`, `stock`, `active` |
| Компатибилност | Compatibility | `id`, `base_product_id`, `complementary_product_id`, `relationship_type`, `priority` |
| Препорака | Recommendation | `id`, `rule_id`, `cart_id`, `displayed_at`, `accepted` |
| Кошничка | Cart | `id`, `user_id`, `session_id`, `created_at`, `status` |
| СтавкаКошничка | CartItem | `cart_id` + `product_id` (composite PK), `recommendation_id`, `quantity` |
| Нарачка | Order | `id`, `user_id`, `cart_id`, `created_at`, `processed_at`, `sales_channel`, `status`, `total`, `delivery_address` |
| СтавкаНарачка | OrderItem | `id`, `order_id`, `product_id`, `recommendation_id`, `quantity`, `unit_price` |
| Плаќање | Payment | `id`, `order_id`, `method`, `amount`, `status`, `provider_reference`, `paid_at` |
| Испорака | Shipment | `id`, `order_id`, `delivery_address`, `phone`, `courier_service`, `tracking_number`, `status`, `attempt_count`, `shipped_at`, `delivered_at` |

## Django and PostgreSQL decisions

- **Identity.** `AUTH_USER_MODEL = "store.User"` was set before the first migration. `AbstractUser` supplies Django's password hash, account fields and authentication integration. The unique email is the login identifier. There is no username column or second profile table. Django adds `last_login`, `is_active`, `is_staff`, `is_superuser`, groups, permissions and their join tables. The customer/manager role is separate from access to Django admin. A profile can be completed after registration.
- **Guest carts.** `Cart.for_guest_session(request.session)` stores an opaque random identifier in the session. The cart never stores the actual authentication session key. A partial unique constraint allows one open guest cart for that identifier. The [login receiver](../store/signals.py) associates only the matching unowned open cart. Django rotates the session key during login and registration. The receiver removes the token after a successful handoff.
- **Relationships.** Django 5.2's `CompositePrimaryKey` preserves the two-column cart line key. `OneToOneField` implements the optional unique order-to-cart link and a maximum of one payment and shipment per order. Every order has an owner. A non-web order can omit its cart. Lines belong to the parent by composition. Protected references prevent deletion of linked products, customers, rules and recommendation history.
- **Order minimum.** Create the order and at least one item together in `transaction.atomic()`. A foreign key alone cannot enforce the parent's minimum of one child. Reversible, deferred PostgreSQL constraint triggers check at commit after inserting an order, deleting a line or moving it to another parent. Removing an entire order and its lines together is valid where no protected references remain. This migration requires PostgreSQL.
- **Amounts and time.** Money uses `DecimalField(14, 2)` and nonnegative checks. Discounts are percentages from 0 through 100 inclusive. `Product.sale_price()` uses Decimal for `price × (100 − discount) / 100` and rounds the final unit price to 0.01 MKD with `ROUND_HALF_UP`. For example, 12.50% off 1,850 is 1,618.75 MKD. Both Django and PostgreSQL enforce the range. Historical order lines retain their unit prices. `subtotal()` and `calculate_total()` use Decimal. Timestamps are timezone-aware. Processing, payment, dispatch and delivery dates may be null until those events occur. The provider reference is optional per UML. Courier name and tracking number may be blank during preparation.
- **Recommendations.** Select one eligible directed rule by ascending priority and ID. A display creates a record with `accepted=False`. The model checks the base line, availability and absence of the complement on display and acceptance. The [purchase functions](../store/purchase.py) accept the offer and insert its line atomically. Both cart and order lines may omit the recommendation. Any supplied reference must be accepted and match the cart and complementary product. Referenced rule products are protected against reassignment.
- **Delivery.** A shipment requires a successful payment on the same order. The default attempt count is zero. The [admin](../store/admin.py) calls `record_failed_attempt()` for an in-transit failure and saves the count and status together. The third failed attempt cancels the shipment and the order. Courier integration and external notifications are outside the demo.
- **Validation boundaries.** Ordinary store model saves validate fields and cross-table rules. Database keys, checks and deferred triggers still apply to bulk writes. Payment approval locks the open cart and stock rows, then compares the server-side checkout snapshot before any order writes.

## Login and cart preservation

Registration uses the existing customer role default, hashes the password with Django, lowercases the email and rejects duplicate addresses ignoring case. A login matches existing mixed-case email addresses. If legacy addresses differ only in case, the exact address must match. The profile form permits only name, phone, address and city changes. Only a CSRF-protected POST logs out.

The [merge operation](../store/cart_login.py) runs in one transaction under row locks on the customer, relevant carts, items and products. The following policy preserves the composite line key and a single recommendation per line.

1. Keep the guest cart as the active cart. Process its lines first, then the customer's other open carts by newest creation time and highest ID first. Skip carts already linked to orders. A login without a matching guest cart leaves the account carts unchanged.
2. Count active stock only. Combine ordinary quantities of the same product up to available stock. Retain excess and unavailable quantities under `saved`. These requests do not reserve stock or count in the active cart indicator.
3. Keep every accepted line intact. If it fits in full and the product has no conflicting origin, move the line and its accepted recommendation together. The transaction changes the cart foreign keys together while retaining the recommendation ID, rule, display time and acceptance. This is the only exception to the normal reassignment guard. Never overwrite a different origin or split a recommended quantity.
4. Mark the former account carts as saved. Keep display history and any quantities that could not merge. Notify the customer and show retained lines on their profile.

## Reports

The [monthly metrics](../store/reports.py) use `Order.objects.realized()` for paid and completed sales across channels. They measure processing from creation to preparation, grouping by creation month. Recommendation displays and acceptances count independently of sales. Only attributed realized lines contribute additional revenue. No report measurements or baselines are seeded.

## Fictional demonstration

Run [the setup commands](../README.md#database-and-sample-data) before using the data.

| ID | Pour-over product | Price in MKD | Stock | Discount |
| --- | --- | ---: | ---: | ---: |
| 301 | Red Hario V60 size 02 | 1,850 | 13 | 0 |
| 302 | Hario V60 size 02 filters, 100 sheets per pack | 650 | 10 packs | 0 |
| 303 | White Hario V60 size 02 | 1,850 | 5 | 0 |

The filter stock, white product ID and stock, zero discounts on the two additional products, relationship label and priority 1 are demonstration choices. The white price comes from screen 01. Product details use existing name and description columns. There is one explicit rule from 301 to 302. The fictional customer at `ana@example.test` has an unusable password. No sales, displays, acceptances, payment details or benchmark values are created.

The command preserves existing quantities, prices and profile data. A conflicting fixed product ID aborts the transaction. After inserting explicit IDs it synchronizes the product sequence for future inserts. Run it only in a dedicated demonstration database.
