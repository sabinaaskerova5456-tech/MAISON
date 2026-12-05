# MAISON Restaurant API

Versioned REST API for the MAISON Restaurant menu, reservations and editorial content. Built with Django REST Framework and PostgreSQL, with JWT authentication and generated OpenAPI documentation.

## Features

- Email-based accounts, validated passwords, JWT access/refresh tokens and profile management.
- Public categories and dish catalogue with search, category/price filters, ordering and pagination.
- Authenticated favorites and reservations scoped to the current user.
- Reservation validation for dates, opening hours and maximum party size; explicit cancellation endpoint.
- Chef profiles, gallery entries, restaurant information and time-bounded homepage banners.
- Django Admin for all restaurant content, with image previews and reservation status management.
- OpenAPI schema and Swagger UI; configurable CORS, throttling, WhiteNoise and PostgreSQL deployment settings.
- Idempotent sample content command. It does not download, fabricate or reference external image files.

## Technology

Python 3.12+, Django 5.2 LTS, Django REST Framework, PostgreSQL, Psycopg 3, Simple JWT, drf-spectacular, django-filter, Pillow, django-cors-headers, WhiteNoise and Gunicorn.

## Architecture

The project is organized into domain-focused Django apps under `apps/`. Each app owns its models, serializers, views, URLs and admin configuration. `config/` contains project settings and root URL routing. API responses use Django REST Framework's paginated response format where applicable.

## Requirements

- Python 3.12 or later.
- PostgreSQL 14 or later for a PostgreSQL-backed environment.
- Git.

A local SQLite fallback is available only when `DATABASE_URL` is unset, which keeps development and automated tests easy to run. Production and Render use PostgreSQL.

## Installation

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Generate a private key and set it as `SECRET_KEY` in `.env`; do not commit `.env`:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

For local PostgreSQL, create a database and role, then set `DATABASE_URL` in `.env`:

```text
DATABASE_URL=postgresql://<user>:<password>@localhost:5432/maison
```

The URL above is a format example only. Keep real credentials in the ignored `.env` file or deployment secret manager.

## Database and Admin

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_maison
python manage.py runserver
```

Open the admin at `http://127.0.0.1:8000/admin/`. Seed data contains five categories, 15 dishes, two chefs, restaurant information, banners and gallery records. Upload original image assets through Django Admin; no fake or third-party image URLs are included.

## API and Documentation

Base URL: `/api/v1/`

API index: `/`, `/api/` or `/api/v1/` returns a JSON directory with resource links, Swagger and the OpenAPI schema.

| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| POST | `/auth/register/` | Public | Register with email and password |
| POST | `/auth/token/` | Public | Obtain JWT access and refresh tokens |
| POST | `/auth/token/refresh/` | Public | Rotate/refresh JWT tokens |
| GET, PATCH, PUT | `/auth/profile/` | JWT | Read or update the current profile |
| GET | `/categories/` | Public | Paginated active categories |
| GET | `/categories/{slug}/` | Public | Category details |
| GET | `/menu/` | Public | Available dishes; supports `search`, `category`, `min_price`, `max_price`, `is_featured`, `ordering`, `page` |
| GET | `/menu/featured/` | Public | Featured available dishes |
| GET | `/menu/{slug}/` | Public | Dish details |
| GET, POST | `/favorites/` | JWT | List favorites or add with `{ "dish_id": 1 }` |
| DELETE | `/favorites/{dish_id}/` | JWT | Remove the current user's favorite |
| GET, POST | `/reservations/` | JWT | List personal reservations or create one |
| GET | `/reservations/{id}/` | JWT | Read a personal reservation |
| POST | `/reservations/{id}/cancel/` | JWT | Cancel a personal reservation |
| GET | `/chefs/` | Public | Active chefs |
| GET | `/chefs/{id}/` | Public | Chef details |
| GET | `/gallery/` | Public | Active gallery entries |
| GET | `/restaurant/info/` | Public | Restaurant details and opening hours |
| GET | `/restaurant/banners/` | Public | Currently active homepage banners |

Use `Authorization: Bearer <access-token>` for protected endpoints. Reservation writes accept `reservation_date` (`YYYY-MM-DD`), `reservation_time` (`HH:MM`), `party_size`, `guest_name`, `guest_phone` and optional `special_requests`. Invalid input returns HTTP 400, unauthenticated access HTTP 401, and inaccessible or missing user-owned records HTTP 404.

Swagger UI: `/api/docs/`  
OpenAPI schema: `/api/schema/`

## Tests

```powershell
python manage.py test tests
python manage.py check
python manage.py makemigrations --check --dry-run
```

Tests use Django's isolated test database and do not require a running PostgreSQL server. To exercise PostgreSQL locally, set `DATABASE_URL` to a local PostgreSQL database before running migrations and tests.

## Deployment on Render

The included `render.yaml` provisions a PostgreSQL database and Python web service. Render installs `requirements.txt`, collects static files, runs migrations before deploy, then serves the WSGI application with Gunicorn. The service generates its own `SECRET_KEY`; production runs with `DEBUG=False` and uses database-backed `DATABASE_URL`.

In the Render Dashboard, configure the existing service as **Web Service**, not **Static Site**:

- Runtime: Python
- Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput --clear`
- Start command: `gunicorn config.wsgi:application`
- Publish directory: leave empty or remove `build`
- Health check: `/api/v1/categories/`

The `RENDER_EXTERNAL_HOSTNAME` environment variable is detected automatically and added to Django's allowed hosts. Set `CORS_ALLOWED_ORIGINS` to the exact frontend origins when a separate browser client is deployed. Set `CSRF_TRUSTED_ORIGINS` to the service's actual HTTPS domains if the Render service name changes. Deployment has not been performed or verified as part of this repository setup.

## Screenshots

No screenshots are included yet. Add genuine captures of Swagger UI and Django Admin under `docs/screenshots/` after running the project; do not use mock or placeholder captures.

## Project Structure

```text
maison_backend/
├── config/
├── apps/
│   ├── accounts/
│   ├── categories/
│   ├── menu/
│   ├── reservations/
│   ├── favorites/
│   ├── chefs/
│   ├── gallery/
│   └── restaurant/
├── media/
├── static/
├── tests/
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── render.yaml
└── manage.py
```
