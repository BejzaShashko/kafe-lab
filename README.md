# Кафе Лаб

Кафе Лаб is a web store prototype for specialty coffee equipment.

The project focuses on recommending compatible products based on
the contents of the customer's shopping cart.

## Live application

https://kafe-lab.onrender.com/

The application may take a little longer to load after a period
of inactivity.

## Features

- Product catalogue with search, filtering and sorting
- Product details and stock availability
- Shopping cart and product recommendations
- User registration and authentication
- Checkout and simulated payment
- Order history and delivery tracking
- Administration and business reports

## Testing the application

To test the recommendation and purchase process:

1. Select the red Hario V60 dripper (size 02).
2. Add it to the shopping cart.
3. Accept the recommended V60 paper filters.
4. Check that the total is 2,500 MKD.
5. Register or sign in to continue.
6. Enter sample delivery information.
7. Complete the simulated payment.
8. Check the order and delivery status in your profile.

The recommendation can also be declined. In that case,
the shopping cart remains unchanged.

## Technologies

- Python and Django
- PostgreSQL
- HTML, CSS and JavaScript
- Render and Neon for deployment

## Local installation

Clone the repository and enter the project directory.

```bash
git clone https://github.com/BejzaShashko/kafe-lab.git
cd kafe-lab
```

Create and activate a virtual environment (Windows PowerShell).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a PostgreSQL database and copy the environment configuration.

```powershell
Copy-Item .env.example .env
```

Set `DATABASE_URL` and `DJANGO_SECRET_KEY` in `.env`
and enable `DJANGO_DEBUG=True` for local development.

Apply the migrations, load the sample products and start the server.

```bash
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

The application will be available at http://127.0.0.1:8000/.

To create a local administrator account:

```bash
python manage.py createsuperuser
```

To run the automated tests:

```bash
python manage.py test
```

The PostgreSQL user needs permission to create a test database.

## Documentation

The `docs` directory contains the database model, UML class
diagram, recommendation process, user stories, business reports
and interface mockups.

## Prototype limitations

Payments are simulated and no real card information is collected.
Delivery statuses are updated manually through Django administration.
Business reports are available to staff users.

