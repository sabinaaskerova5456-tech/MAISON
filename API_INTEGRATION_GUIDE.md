# MAISON Restaurant API integration guide

## Base URL and deployment

Local development: `http://127.0.0.1:8000/api/`  
Render: `https://restoran-dtbf.onrender.com/api/`

The Render blueprint in `render.yaml` provisions PostgreSQL and configures the service. The build script installs dependencies, collects static files, migrates the database, and runs `seed_maison`; startup repeats migrations and seeding before starting Gunicorn. CORS is enabled for all origins with credentials. Set `MAISON_OWNER_PASSWORD`, `MAISON_ADMIN_PASSWORD`, `MAISON_WAITER_PASSWORD`, and `MAISON_KITCHEN_PASSWORD` in the Render environment using the account passwords you want seeded. For local startup, copy `.env.example` to `.env`, set those passwords, then run `run_local.bat`. Alternatively, set the same environment variables and run `python manage.py migrate`, `python manage.py seed_maison`, and `python manage.py runserver`. Set `FRONTEND_URL` to the web app URL used in password reset emails and configure SMTP credentials for password recovery. Local `DEBUG` defaults to true when no `DATABASE_URL` is set; set `DEBUG=False` and a unique `SECRET_KEY` for production.

Render build command:

```text
bash build.sh
```

Render start command (database migration and demo seeding run once in the build script):

```text
gunicorn maison_api.wsgi:application --bind 0.0.0.0:$PORT
```

Set `SECRET_KEY`, `DEBUG=False`, `DATABASE_URL`, `ALLOWED_HOSTS`, and all four `MAISON_*_PASSWORD` variables. If `DATABASE_URL` is unset, local development uses SQLite. Django Admin is at `/admin/`.

## OpenAPI and health

* `GET /api/health/` — public healthcheck, `{"status":"ok"}`.
* `GET /api/schema/` — OpenAPI schema.
* `GET /api/docs/` — Swagger UI.
* `GET /api/redoc/` — ReDoc.

## Authentication

Staff endpoints require an access token:

```http
Authorization: Bearer <access>
```

Staff accounts created by `python manage.py seed_maison` use passwords configured through environment variables:

| Role | Email | Password variable |
|---|---|---|
| owner | `owner@restaurant.com` | `MAISON_OWNER_PASSWORD` |
| admin | `adminka@restaurant.com` | `MAISON_ADMIN_PASSWORD` |
| waiter | `waitress@restaurant.kg` | `MAISON_WAITER_PASSWORD` |
| kitchen | `chef@restaurant.com` | `MAISON_KITCHEN_PASSWORD` |

`POST /api/auth/login/` accepts either email or username (case-insensitive, surrounding whitespace ignored):

```json
{"email":"waitress@restaurant.kg","password":"<configured-password>"}
```

Swagger also includes an Owner login example for `owner@restaurant.com`. The seeded Owner password is supplied through the `MAISON_OWNER_PASSWORD` environment variable; do not commit it to source control.

Returns `access`, `refresh`, and `user` (`id`, `name`, `email`, `role`, `phone`, `is_on_shift`, `shift_name`). Invalid credentials return HTTP 400 and `{"detail":"Invalid email or password."}`. Refresh with `POST /api/auth/refresh/` and `{"refresh":"<refresh>"}`. `GET /api/auth/me/` returns the current staff profile.

`POST /api/auth/forgot-password/` accepts `{"email":"staff@example.com"}` and sends an expiring reset link if the account exists; the response does not reveal account existence. Configure SMTP environment variables. `POST /api/auth/reset-password/` accepts `{"uid":"...","token":"...","new_password":"..."}`.

Roles: `owner` and `admin` have administrative access to the menu, analytics, reservations, tables and orders; `waiter` can manage floor/reservation/order flows and see their workspace; `kitchen` can access the KDS queue and update preparation state. Guest menu reads and guest reservation creation are public.

## Enums and common response conventions

* Dish `kitchen_station`: `hot`, `cold`.
* Reservation `status`: `pending`, `confirmed`, `arrived`, `seated`, `completed`, `cancelled`.
* Reservation `source`: `phone`, `website`, `walk_in`, `social`.
* Table `status` in responses: `free`, `occupied`, `reserved`.
* Order `order_type`: `dine_in`, `takeaway`, `delivery`.
* Order `status`: `new`, `preparing`, `ready`, `completed`, `cancelled`.
* Order item `status`: `new`, `preparing`, `ready`, `served`, `cancelled`.
* Payment `payment_method`: `cash`, `card`, `mobile`.
* All menu/order prices and totals are integer Kyrgyz som (сом). API errors use DRF's standard JSON validation format and 4xx status codes.
* List responses use `results`; reservation and order lists include a `summary`.

## Guest menu and reservation

* `GET /api/menu/categories/`
* `GET /api/menu/dishes/?category=starters&is_featured=true&kitchen_station=cold&search=tartar`
* `GET /api/menu/dishes/{id}/`
* Admin-only menu writes use standard `POST`, `PATCH`, and `DELETE` on those category/dish resource paths.

Example dish:

```json
{
  "id": 1,
  "category": 1,
  "category_title": "Основное меню",
  "title": "Филе миньон",
  "slug": "file-minion",
  "description": "Филе миньон от шеф-повара MAISON.",
  "price": 1890,
  "badge": "Хит",
  "allergens_and_composition": "Говядина, сливочное масло. Аллерген: молочные продукты.",
  "kitchen_station": "hot",
  "is_featured": true,
  "is_available": true,
  "image_url": ""
}
```

Public booking: `POST /api/reservations/public/`. It accepts guest name, phone, optional email, `date` (`YYYY-MM-DD`), `time` (`HH:MM`), optional duration/guest count/notes. The server assigns a booking code and pending status:

```json
{
  "guest_name": "Мария Иванова",
  "phone": "+996555123456",
  "date": "2026-12-20",
  "time": "20:00",
  "duration_minutes": 120,
  "guests_count": 4,
  "notes": "Столик у окна"
}
```

## Reservations

Staff routes: `GET|POST /api/reservations/`, `GET|PATCH|DELETE /api/reservations/{id}/`. Filters: `date=YYYY-MM-DD`, `status=<enum>`, `search=<guest/phone/code>`. A DELETE cancels the reservation (soft delete) and preserves its history. Details include history and up to 10 previous completed visits for the same phone number.

```json
{
  "guest_name": "Мария Иванова",
  "phone": "+996555123456",
  "date": "2026-12-20",
  "time": "20:00",
  "duration_minutes": 120,
  "guests_count": 4,
  "source": "phone",
  "status": "confirmed",
  "table": 3,
  "notes": "Столик у окна",
  "assigned_to": 2
}
```

Response contains generated `code` (for example `Б-024`), table code, assigned staff display name, timestamps and chronological `history`. List `summary` contains today's `total`, nearest upcoming `nearest_time`, and `awaiting_confirmation`.

## Hall tables

* `GET /api/tables/` returns T01–T12, capacity, current status, active order/reservation, and waiter.
* `POST /api/tables/{id}/assign-guest/` accepts either `{"reservation_id":24}` or `{"guests_count":2}` for a walk-in. Assigning creates an active dine-in order and assigns the current waiter.
* `POST /api/tables/{id}/release/` clears the waiter assignment only if there is no active order.

## Orders and waiter workspace

* `GET|POST /api/orders/`; filters `status`, `order_type`, and `search`.
* `GET /api/orders/{id}/`
* `POST /api/orders/{id}/add-items/` — `{"items":[{"dish_id":1,"quantity":2,"note":"Средняя прожарка"}]}`
* `POST /api/orders/{id}/pay/` — `{"payment_method":"card"}`
* `PATCH /api/orders/{id}/transfer-table/` — `{"table_id":6}`
* `POST /api/orders/{id}/comment/` — `{"comment":"Без орехов"}`
* `GET /api/waiter/my-tables/`
* `POST /api/waiter/orders/{id}/mark-served/` — mark all ready items served, or specify `{"item_ids":[10,11]}`.

Create order:

```json
{
  "order_type": "dine_in",
  "table_id": 4,
  "guests_count": 2,
  "comment": "Средняя прожарка",
  "items": [
    {"dish_id": 1, "quantity": 1, "note": "Средняя прожарка"},
    {"dish_id": 2, "quantity": 1}
  ]
}
```

The backend snapshots dish names and prices, calculates totals, assigns an order number (`№1038` and up), and makes items available to the kitchen queue. Order detail includes item progress, payment fields, and audit history. List summary counters are `active`, `new`, `preparing`, and `ready`.

## Kitchen queue

* `GET /api/kitchen/queue/?station=all|hot|cold` returns `new`, `preparing`, and `ready` item groups with order/table, cooking note, station and elapsed seconds.
* `POST /api/kitchen/orders/{id}/start/` transitions new items to preparing.
* `POST /api/kitchen/orders/{id}/ready/` transitions preparing items to ready.

Both kitchen transitions update item timestamps, aggregate order state and history. Only `admin`/`kitchen` roles can use these routes.

## Shift overview and analytics

* `GET /api/analytics/shift-overview/` — current-day revenue, order/guest/reservation counts, average check, table occupancy, upcoming bookings, active orders, popular dishes, and order status counts. Accessible to admin/waiter.
* `GET /api/analytics/report/?period=today|7d|month` — paid-sales time series, channel revenue/order counts and percentages, popular dishes, and comparison with the immediately preceding equal-length period. Admin only.
* Custom report: `GET /api/analytics/report/?period=custom&start=2026-12-01&end=2026-12-05`.
