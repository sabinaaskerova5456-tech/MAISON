import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Category, Dish, Order, Reservation, RestaurantTable, StaffProfile

User = get_user_model()
TEST_SEED_PASSWORDS = {
    "MAISON_OWNER_PASSWORD": "test-owner-password",
    "MAISON_ADMIN_PASSWORD": "test-admin-password",
    "MAISON_WAITER_PASSWORD": "test-waiter-password",
    "MAISON_KITCHEN_PASSWORD": "test-kitchen-password",
}


def seed_demo_data():
    with patch.dict(os.environ, TEST_SEED_PASSWORDS):
        call_command("seed_maison", verbosity=0)


class SeedAndAuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_demo_data()

    def test_seed_creates_and_resets_exact_staff_accounts(self):
        expected = {
            "owner@restaurant.com": ("Владелец", "Ресторана", "owner", True, "MAISON_OWNER_PASSWORD"),
            "waitress@restaurant.kg": ("Данияр", "Беков", "waiter", False, "MAISON_WAITER_PASSWORD"),
            "adminka@restaurant.com": ("Алина", "Орлова", "admin", True, "MAISON_ADMIN_PASSWORD"),
            "chef@restaurant.com": ("Руслан", "Ким", "kitchen", False, "MAISON_KITCHEN_PASSWORD"),
        }
        for email, (first_name, last_name, role, is_admin, password_setting) in expected.items():
            user = User.objects.get(email=email)
            self.assertTrue(user.is_active)
            self.assertEqual((user.first_name, user.last_name), (first_name, last_name))
            self.assertEqual(user.staff_profile.role, role)
            self.assertEqual(user.is_staff, is_admin)
            self.assertEqual(user.is_superuser, is_admin)
            self.assertTrue(user.check_password(TEST_SEED_PASSWORDS[password_setting]))

        seed_demo_data()
        self.assertEqual(User.objects.filter(email__in=expected).count(), 4)
        self.assertEqual(StaffProfile.objects.count(), 4)

    def test_owner_login_returns_owner_role_and_administrative_access(self):
        response = APIClient().post(
            "/api/auth/login/",
            {
                "email": "owner@restaurant.com",
                "password": TEST_SEED_PASSWORDS["MAISON_OWNER_PASSWORD"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["user"]["role"], "owner")

        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        self.assertEqual(client.get("/api/analytics/report/?period=today").status_code, 200)

    def test_seed_updates_existing_email_account_with_legacy_username(self):
        user = User.objects.get(email="waitress@restaurant.kg")
        user.username = "legacy-waiter"
        user.set_password("old-password")
        user.save()

        seed_demo_data()

        user.refresh_from_db()
        self.assertEqual(user.username, "waitress@restaurant.kg")
        self.assertTrue(user.is_active)
        self.assertTrue(user.check_password(TEST_SEED_PASSWORDS["MAISON_WAITER_PASSWORD"]))
        self.assertEqual(User.objects.filter(email="waitress@restaurant.kg").count(), 1)

    def test_login_accepts_case_insensitive_trimmed_email_or_username(self):
        client = APIClient()
        waiter = User.objects.get(email="waitress@restaurant.kg")
        waiter.username = "waiter"
        waiter.save(update_fields=["username"])
        for field, identifier in [
            ("email", "  WAITRESS@RESTAURANT.KG "),
            ("username", "  WAITER "),
        ]:
            response = client.post(
                "/api/auth/login/",
                {field: identifier, "password": TEST_SEED_PASSWORDS["MAISON_WAITER_PASSWORD"]},
                format="json",
            )
            self.assertEqual(response.status_code, 200, response.data)
            self.assertIn("access", response.data)
            self.assertIn("refresh", response.data)
            self.assertEqual(response.data["user"]["role"], "waiter")
            self.assertEqual(response.data["user"]["name"], "Данияр Беков")
            self.assertIn("id", response.data["user"])
            self.assertEqual(response.data["user"]["email"], "waitress@restaurant.kg")

    def test_login_preflight_allows_local_frontend_and_auth_headers(self):
        for origin in [
            "http://localhost:55016",
            "http://127.0.0.1:55016",
            "https://restaurant.example",
        ]:
            response = APIClient().options(
                "/api/auth/login/",
                HTTP_ORIGIN=origin,
                HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
                HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type",
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Access-Control-Allow-Origin"], origin)
            self.assertEqual(response["Access-Control-Allow-Credentials"], "true")
            self.assertIn("POST", response["Access-Control-Allow-Methods"])
            self.assertIn("OPTIONS", response["Access-Control-Allow-Methods"])
            self.assertIn("authorization", response["Access-Control-Allow-Headers"])
            self.assertIn("content-type", response["Access-Control-Allow-Headers"])

    def test_invalid_login_returns_exact_json_400(self):
        response = APIClient().post(
            "/api/auth/login/",
            {"email": "waitress@restaurant.kg", "password": "wrong"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"detail": "Invalid email or password."})


class PublicAndDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_demo_data()

    def test_public_menu_health_and_guest_booking(self):
        client = APIClient()
        self.assertEqual(client.get("/api/health/").data, {"status": "ok"})
        self.assertEqual(client.get("/api/menu/categories/").status_code, 200)
        featured = client.get("/api/menu/dishes/?is_featured=true&search=minion")
        self.assertEqual(featured.status_code, 200)
        self.assertEqual(featured.data[0]["price"], 1890)
        self.assertEqual(client.get("/api/menu/dishes/?kitchen_station=invalid").status_code, 200)

        response = client.post(
            "/api/reservations/",
            {
                "guest_name": "Test Guest",
                "phone": "+996555999999",
                "date": "2027-01-15",
                "time": "19:00",
                "guests_count": 2,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["code"], "Б-025")
        self.assertEqual(response.data["source"], "website")

    def test_seeded_shift_overview_matches_demo_kpis(self):
        client = APIClient()
        login = client.post(
            "/api/auth/login/",
            {"email": "waitress@restaurant.kg", "password": TEST_SEED_PASSWORDS["MAISON_WAITER_PASSWORD"]},
            format="json",
        )
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        response = client.get("/api/analytics/shift-overview/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["kpis"]["revenue"], 180000)
        self.assertEqual(response.data["kpis"]["guests"], 60)
        self.assertEqual(response.data["kpis"]["reservations"], 18)
        self.assertEqual(response.data["kpis"]["average_check"], 3000)
        self.assertEqual((response.data["kpis"]["occupied_tables"], response.data["kpis"]["total_tables"]), (7, 12))

    def test_seeded_demo_entities_include_requested_menu_tables_and_orders(self):
        self.assertEqual(RestaurantTable.objects.count(), 12)
        self.assertEqual(Reservation.objects.filter(code="Б-024").count(), 1)
        self.assertEqual(Order.objects.filter(number__gte=1038, number__lte=1045).count(), 8)
        self.assertTrue(Dish.objects.filter(title="Филе миньон", price=1890).exists())
        self.assertTrue(Category.objects.exists())

    def test_staff_order_and_kitchen_workflow(self):
        client = APIClient()
        login = client.post(
            "/api/auth/login/",
            {"username": "waitress@restaurant.kg", "password": TEST_SEED_PASSWORDS["MAISON_WAITER_PASSWORD"]},
            format="json",
        )
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        table = RestaurantTable.objects.get(code="T12")
        dish = Dish.objects.get(slug="file-minion")
        created = client.post(
            "/api/orders/",
            {
                "order_type": "dine_in",
                "table_id": table.id,
                "guests_count": 2,
                "items": [{"dish_id": dish.id, "quantity": 2}],
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        order_id = created.data["id"]
        self.assertEqual(created.data["total"], 3780)

        kitchen_login = client.post(
            "/api/auth/login/",
            {"username": "chef@restaurant.com", "password": TEST_SEED_PASSWORDS["MAISON_KITCHEN_PASSWORD"]},
            format="json",
        )
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {kitchen_login.data['access']}")
        self.assertEqual(client.get("/api/kitchen/queue/?station=hot").status_code, 200)
        self.assertEqual(client.post(f"/api/kitchen/orders/{order_id}/start/", {}, format="json").status_code, 200)
        ready = client.post(f"/api/kitchen/orders/{order_id}/ready/", {}, format="json")
        self.assertEqual(ready.status_code, 200, ready.data)
        self.assertEqual(ready.data["status"], "ready")

        client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        served = client.post(f"/api/waiter/orders/{order_id}/mark-served/", {}, format="json")
        self.assertEqual(served.status_code, 200, served.data)
        self.assertEqual(served.data["status"], "completed")

    def test_swagger_and_openapi_schema_are_served(self):
        client = APIClient()
        root = client.get("/")
        self.assertEqual(root.status_code, 200)
        self.assertIn(b"swagger-ui", root.content.lower())
        self.assertEqual(client.get("/api/schema/").status_code, 200)
        self.assertEqual(client.get("/api/docs/").status_code, 200)
        self.assertEqual(client.get("/api/redoc/").status_code, 200)
        self.assertEqual(client.get("/api/health/").status_code, 200)
