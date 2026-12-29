# Кафе Лаб

Кафе Лаб is a web store for specialty coffee equipment.
The main functionality is recommending compatible products
based on the contents of the shopping cart.

## Technology stack

- Python and Django
- PostgreSQL
- Django templates, HTML, CSS and JavaScript
- Django authentication and administration

## Project structure

- `config/` – Django settings and project configuration
- `store/` – models, views, forms and business logic
- `store/templates/` – HTML templates
- `store/static/` – styles, scripts and images
- `docs/` – diagrams, requirements and interface mockups

## Coding guidelines

- Follow the existing project structure and naming conventions.
- Use Django ORM for database operations.
- Keep business logic separate from templates.
- Use Decimal for monetary calculations.
- Display prices in Macedonian denars.
- Keep the customer interface in Macedonian.
- Follow the mobile mockups in `docs/mockups/`.
- Avoid unnecessary dependencies.

## Business rules

- Customers can browse products and add them to the cart
  without signing in.
- Authentication is required to complete an order.
- Preserve the guest cart after login.
- Product quantities cannot exceed available stock.
- Recommendations are based on existing compatibility rules.
- Do not recommend unavailable products or products already
  in the cart.
- Customers can accept or decline a recommendation.
- Preserve the recommendation reference when creating order items.
- Create a shipment only after successful payment.
- Cancel the shipment after three unsuccessful delivery attempts.

## Database

Follow the logical model documented in `docs/erd.mmd`.
Keep the existing relationships and constraints consistent
with the business rules.

Create migrations when changing database models.

## Security

- Store credentials and secret keys in `.env`.
- Never commit sensitive information.
- Validate user input and calculate prices on the server.
- Restrict administrative functionality to authorized users.
- Use simulated payments without collecting card details.

## Testing

Run the following commands after making changes:

    python manage.py check
    python manage.py test

When changing models, also run:

    python manage.py makemigrations --check --dry-run

Check the affected functionality against the user stories
in `docs/user-stories.md`.