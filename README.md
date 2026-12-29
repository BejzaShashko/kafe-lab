# KAFE LAB · кафе лаб

KAFE LAB is a Macedonian web store project for specialized coffee preparation equipment. Its central example is an explicit compatibility rule between the red Hario V60 size 02 dripper and matching size 02 paper filters.

**University prototype.** Browse the Macedonian catalogue, add the red V60, accept the compatible filters and continue to checkout. Sign in or register to keep the cart. Enter fictional delivery details and choose a simulated payment outcome. Approval creates a 2,500 MKD order for one of each product, a payment record and a shipment. Declining preserves the cart for retry. Find shipment tracking in **Профил → Мои нарачки**.

## Local setup

Use Python 3.14 and an isolated environment. Run these PowerShell commands from the directory containing `manage.py` on a fresh checkout.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$key = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
if (-not (Test-Path .env)) {
    (Get-Content .env.example) -replace '^DJANGO_SECRET_KEY=$', "DJANGO_SECRET_KEY=$key" |
        Set-Content .env -Encoding ascii
}
Remove-Variable key
```

This workspace already has an ignored `.venv` and local `.env`. On macOS or Linux use `python3 -m venv .venv`, the interpreter `.venv/bin/python` and a private copy of `.env.example` with a freshly generated key.

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required random local secret. Keep it out of version control. |
| `DATABASE_URL` | Required PostgreSQL URL for a dedicated local database. Replace the example address with the actual connection URL in the ignored `.env`. |
| `DJANGO_DEBUG` | Defaults to false. Set true only for local HTTP development. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts. Defaults to local hosts. |

Process environment variables take precedence over `.env`. Use fictitious data. Keep private coursework, credentials and courier files outside Git.

## Database and sample data

**This workspace** has an isolated PostgreSQL 18.4 cluster in the ignored `private/pgdata` folder. Its local connection is already in the ignored `.env`. It listens on `127.0.0.1:55432` while running. It is separate from the default server on port 5432. Start it from this project directory in PowerShell when needed.

```powershell
$pgCtl = 'C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe'
& $pgCtl -D private/pgdata -l private/postgres.log -w start
```

**On a fresh checkout**, supply your own empty PostgreSQL database and a dedicated local role that owns it. Set `DATABASE_URL` in `.env` using the form `postgresql://USER:PASSWORD@HOST:PORT/DATABASE` with URL-encoded credentials. A role with `CREATEDB` is required for the test runner. Do not reuse a database already migrated with Django's default user. The custom email-based user belongs in the first migration.

**On either setup**, run the following from the project directory. Both commands can be repeated.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
```

The [demonstration data](docs/database.md#fictional-demonstration) contains one category, three products, one directed compatibility rule and one fictional customer with an unusable password. The command preserves existing stock and creates no report measurements. Only run it against a demonstration database.

## Run the storefront

With the database running and migrations applied, use PowerShell in the project directory. Enable debug only for local HTTP development so Django serves the static assets and accepts local cookies.

```powershell
$env:DJANGO_DEBUG = 'True'
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open the [catalogue](http://127.0.0.1:8000/), the [red V60](http://127.0.0.1:8000/products/301/) or [registration](http://127.0.0.1:8000/register/). Register a fictional customer to try the profile and logout. The seeded account cannot sign in with a password. Use Ctrl+C to stop a foreground server. Remove the local override with `Remove-Item Env:DJANGO_DEBUG` when finished.

| Browser capture | Catalogue | Product details |
| --- | --- | --- |
| 390 × 844 at 2× | [Mobile](docs/screenshots/catalogue-mobile.png) | [Mobile](docs/screenshots/detail-mobile.png) |
| 1440 × 900 | [Desktop](docs/screenshots/catalogue-desktop.png) | [Desktop](docs/screenshots/detail-desktop.png) |

## Staff demo

Run `.\.venv\Scripts\python.exe manage.py createsuperuser` once for a local staff login. In [Django admin](http://127.0.0.1:8000/admin/), edit products and compatibility rules or inspect orders. Select a shipment in the list and run **Премини во следниот статус** to move from created → prepared → handed over → in transit → delivered. A failed attempt requires a return to transit before retry. The third failure cancels delivery. [Monthly reports](http://127.0.0.1:8000/reports/) are staff-only.

## Publish the demo on Render

1. Push this project directory to GitHub with [render.yaml](render.yaml) at the repository root. Keep `.env`, `private/`, `.venv/` and coursework originals out of Git.
2. Create a dedicated [Neon database](https://neon.com/docs/guides/django). In [Render](https://render.com/docs/blueprint-spec), create a Blueprint from the repository and set `DATABASE_URL` to the Neon connection string including its TLS options. Render generates the Django secret. The build collects static assets and applies migrations. Gunicorn serves Django with WhiteNoise.
3. Once the build succeeds, run `python manage.py seed_demo` and `python manage.py createsuperuser` once against that database. Use a Render shell if available or a separate local PowerShell 7 session in this directory with the virtual environment activated. For the latter, enter `$env:DATABASE_URL = Read-Host 'Neon URL' -MaskInput` before the commands and close the session afterwards. Never run the test suite against Neon.
4. Open the assigned HTTPS URL and verify a fictional purchase. The simulator never asks for card information.

## Verify the prototype

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe manage.py check --database default
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py test -v 2
```

The full suite creates a separate PostgreSQL test database and removes it afterward. The two foundation smoke tests can still run without a server using `python manage.py test config.tests` inside the virtual environment. There is no SQLite fallback.

After stopping the application, stop this workspace's isolated database with the same PowerShell variable. Data remains on disk.

```powershell
& $pgCtl -D private/pgdata -w stop
```

## Specifications and workflow

| Reference | What to use it for |
| --- | --- |
| [Plan and open questions](docs/plan.md) | Approved scope, later increments and decisions to resolve |
| [ERD](docs/erd.mmd) · [UML class diagram](docs/class-diagram.puml) | Homework 2 relations, constraints and service responsibilities |
| [Database mapping](docs/database.md) | All 72 logical attributes, Django adaptations, validation and demonstration choices |
| [Process](docs/recommendation-process.mmd) · [User story](docs/user-stories.md) | Recommendation flow and all five Homework 3 scenarios |
| [Business reports](docs/reports.md) | Manager metrics, inputs and formulas |
| [Mobile design](docs/mockups/README.md) | Six final Figma exports, photo references and palette |
| [Project instructions](AGENTS.md) | Architecture, coding conventions, business rules and security |
| [Implement a feature](.agents/skills/implement-feature/SKILL.md) · [Review code](.agents/skills/code-review/SKILL.md) | Exercise 7 test-first development and review |

The project uses Django 5.2, Django Authentication, Django templates and ORM, PostgreSQL via Psycopg, and django-environ for configuration. The storefront uses HTML, CSS and vanilla JavaScript. [Inter](https://github.com/rsms/inter) is served locally under the [SIL Open Font License](store/static/store/fonts/Inter-LICENSE.txt). Courier updates in the prototype are manual.
