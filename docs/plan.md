# KAFE LAB implementation plan

## Phase 1 · Foundation

1. Check Homework 1–3 against the six Figma exports and two photos. Keep coursework and personal data outside the project.
2. Transcribe the logical diagrams, acceptance scenarios and reporting requirements. Record unresolved mappings below.
3. Establish project instructions, implementation and review skills, an isolated Django environment and PostgreSQL settings. Verify without creating business tables.

## Phase 2 · Database and demonstration data

The [Django mapping](database.md), migrations and `seed_demo` cover the persistence increment. The login receiver associates a guest cart with a customer.

## Phase 3 · Customer storefront and authentication

Use the [mobile design](mockups/README.md) for the catalogue, details and shared account layout. The [storefront tests](../store/test_storefront.py) cover search, type and stock filters, prices, availability, customer registration, login, profile edits, logout and session cart preservation. The detail control previews adding an item without writing to a cart. The percentage calculation and login merge rules are documented in the [database mapping](database.md).

## Approved functional prototype

| Increment | Scope | First evidence to obtain |
| --- | --- | --- |
| 1. Cart and recommendations | Edit quantities, show a rule-based offer and preserve accepted lines after login. | [Scenarios](user-stories.md) and screens 03–04. |
| 2. Management | Manager access, product, category, inventory, price, discount and rule maintenance. | Permission checks, denied changes, stock and percentage boundaries. |
| 3. Orders and payment | Require login, review delivery details and use the local simulator. | Retry, changed stock, duplicate success, one shipment on success and screen 05. |
| 4. Delivery | Manual admin updates, tracking and retry. Courier CSV and notifications are outside the prototype. | Third failed attempt, terminal states and screen 06. |
| 5. Reporting | Monthly staff metrics for all four [reports](reports.md). | Compare aggregates with the demonstration purchase. |

See [README](../README.md) for local use and Render configuration. Publishing requires separate authorization.

## Specification questions

Page numbers refer to the combined Homework 1–3 PDF. Keep the [relational model](erd.mmd) unchanged while resolving these issues.

| Area | Evidence and decision needed |
| --- | --- |
| Authentication (resolved) | Pages 5 and 9 give one Корисник with unique email, password hash and role. Phase 2 maps it to one Django user with no username. See [the mapping](database.md). |
| Product presentation | Pages 2 and 8 group by method. Type filters derive from names and leave Pour-over intact. Product IDs select static images. The compatibility explanation uses the matched product details or the rule label. |
| Examples and design | Screen 01 shows a white V60 at 1,850 MKD. Its photo comes from the mockup because no standalone file was supplied. Filter and white dripper stock are demo quantities. Phase 3 specifies Inter and a responsive interpretation of the mobile screens. |
| Recommendation trigger | Following screen 03 and page 15, show one eligible rule after adding the base item. Lowest numerical priority wins, then lowest rule ID. Reject a stale acceptance with a message and leave the cart intact. |
| Cart and availability | Preserve the [login merge policy](database.md#login-and-cart-preservation). Quantity edits retain the origin of the whole composite cart line. Removing and manually re-adding an item creates a new line without attribution. |
| Delivery data | Store the recipient, street, four-digit postal code and city together in the existing order and shipment addresses. Store the phone on the shipment. |
| Payments and reservations | The prototype brief supersedes the earlier pre-payment reservation step. Keep a checkout snapshot in the session. Only simulated approval creates the paid order, payment and shipment and deducts stock. |
| Courier exchange | Pages 6 and 10 define states and retries. CSV headers, encoding, status codes and how to identify duplicate attempt events are unspecified. A repeated import must not trigger premature cancellation. |
| Reports and history | Paid or completed orders count across all channels. Group orders by creation month and recommendations by display month. Processing ends when the shipment is prepared. Historical baselines and ranking charts remain outside the basic staff page. |

Homework 1 includes migration from an earlier Instagram shop. Page 6 requires eligibility checks, cleaning, validation, correction or rejection and a migration report. Real migration is outside this demonstration. No scraping of private messages. The external payment boundary is simulated as explicitly requested.
