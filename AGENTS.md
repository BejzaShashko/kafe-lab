# KAFE LAB · кафе лаб

A Macedonian store for home coffee preparation equipment in North Macedonia.
Coffee and large coffee machines are outside the first release.

## Authority and scope

- The approved university prototype includes the purchase flow, Django admin, basic reports and Render configuration. Publication requires separate approval.
- The combined Homework 1–3 PDF is the source for domain decisions. Keep private originals outside Git. Page references below are PDF pages.
- Homework 1, pp. 1–2 defines the goals, scope and technologies. Homework 2, pp. 3–10 defines the logical model and workflows.
- Follow `docs/erd.mmd` (p. 5) for all 11 relations, attributes, keys and cardinalities. The token `field` avoids assuming SQL types.
- Follow `docs/class-diagram.puml` (p. 9) for responsibilities, signatures, composition and dependencies. The UML lists selected attributes only.
- Use `docs/recommendation-process.mmd` (pp. 6, 9, 11, 15) and `docs/user-stories.md` (p. 15) for the recommendation flow and its five acceptance scenarios.
- Use `docs/mockups/` in order, `docs/products/` and pp. 11–12 for customer screens. Use `docs/reports.md` and pp. 13–14 for manager metrics.
- Read `docs/plan.md` for unresolved decisions. Report missing or conflicting rules with their sources. Document the reason and impact of any proposed schema change before implementing it.
- Auditory exercise 7, slides 5–16 guides the iterative workflow. Its example stack and deployment steps do not change this project's scope.

## Architecture and conventions

- Use Python, Django 5.2, Django ORM, PostgreSQL, Django Authentication and sessions. Keep a single Django project in `config/` and a store app in `store/`.
- Use four-space Python indentation, UTF-8, snake_case functions and fields, PascalCase classes and descriptive test names. Document mappings to the Macedonian model when implementing them.
- Put persistent entities and invariants in models. Keep HTTP views small. Validate inputs with Django forms. Keep multi-step business operations in the corresponding UML services.
- Use Django templates, HTML, CSS and vanilla JavaScript. Store templates under `store/templates/store/` and assets under `store/static/store/` when needed.
- Customer text is Macedonian Cyrillic. Match the mobile mockups at 390 × 844, the supplied palette, local Inter font and product photos. Check desktop widths too. Use the product type filters independently of the preparation category.
- Product discounts are percentages in [0, 100]. Use Product.sale_price() and round the Decimal unit price to 0.01 MKD with ROUND_HALF_UP.
- Use Decimal for MKD, server-calculated totals, historical order-line unit prices and timezone-aware timestamps. Never trust posted prices, roles, stock or payment outcomes.
- Group dependent writes in `transaction.atomic()`. Guard inventory against concurrent updates. Make retries safe for payment, recommendation acceptance and CSV imports.
- Follow `docs/database.md` for the Django field mapping. Use `settings.AUTH_USER_MODEL` (store.User), unique email and Django password hashing and validation. Do not build a second password store.
- Keep the composite cart-line key (cart, product). A cart can have no user. An order must have a user and may reference at most one unique cart.

## Business rules

- Allow guests and customers to browse, search, filter, sort and inspect price and stock, choose positive available quantities, edit the cart and remove lines.
- Identify the guest cart by session. On login keep its identity and give its lines priority. Merge account lines under stock limits per `docs/database.md`. Show saved surplus or conflicting origins on the profile. Preserve accepted IDs and quantities.
- After adding the base product, consider explicit directed compatibility rules only. Exclude unavailable products and products already in the cart. No machine learning.
- Record each displayed recommendation with its rule, cart and date and `Прифатена = false`. Show product, price and explanation. No eligible recommendation means no popup.
- On acceptance recheck availability, add the complement, link the cart line and mark the recommendation accepted together. Carry the link into the order line. Closing or declining keeps the original cart and unaccepted record.
- The demo rule is red Hario V60 02 (301, 1,850 MKD, stock 13) to paper filters V60 02 (302, 650 MKD). One of each totals 2,500 MKD.
- Require authentication for checkout and payment. The approved prototype keeps delivery details and the price snapshot in the session until the simulation succeeds. Declines permit retry or cancellation without stock changes.
- After simulated approval, lock and recheck items, then create the order, priced lines, successful payment and shipment with zero attempts, decrement stock and convert the cart in one transaction.
- Prepare and export shipments, hand them to the courier and import CSV status updates. Track in-transit, failed, delivered and cancelled states per pp. 6 and 10.
- Count each distinct failed attempt once. Retry below three. Cancel the shipment at three and notify the customer of delivery or cancellation.
- On cancellation after failed delivery, the manager arranges return and manual refund. Restore stock only after physical receipt and inspection.
- Restrict management of products, categories, stock, prices, discounts, rules, orders, payments, courier files and reports to authorized managers.
- Use `Order.objects.realized()` for sales on every channel. Only paid or completed orders count. Preserve display counts without orders and use the four report definitions. Never fabricate a baseline.

## Security and privacy

- Load secrets and database settings from the environment or ignored local `.env`. Keep debug off outside local development. Never expose credentials in code, logs, errors or tests.
- Enforce ownership and manager permissions server-side on each operation. Use CSRF protection, safe HTTP methods, template escaping and parameterized ORM queries.
- Never collect, transmit, persist or log actual card data. Use fictitious demonstration records and simulated payment references only.
- Validate CSV content and state transitions. Protect spreadsheet exports against formula injection. Keep uploads, customer data, PDFs, private messages and credentials out of Git.
- No external publishing, real data migration or deployment without explicit authorization.

## Verification

Use the virtual environment described in `README.md`. With that environment activated, run from this directory.

```sh
python manage.py check
python manage.py test config.tests -v 2
python manage.py test
python -m pip check
```

- Apply `.agents/skills/implement-feature/SKILL.md` for scoped implementation and `.agents/skills/code-review/SKILL.md` for review.
- Write tests first, observe the intended failure, implement, rerun and fix. For model changes also run `python manage.py makemigrations --check --dry-run` with a disposable local PostgreSQL setup.
- Use the dedicated local PostgreSQL instance described in `README.md`. Django creates a separate test database for ORM tests. The two foundation checks in config.tests skip database setup. Never point tests at live data.
- Report the actual commands, results and skipped coverage. A passing system check alone does not demonstrate database connectivity or deployment.
