from datetime import time, timedelta

from decouple import config
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from restaurant.models import (
    Category,
    Dish,
    Order,
    OrderHistory,
    OrderItem,
    OrderItemStatus,
    OrderStatus,
    OrderType,
    Reservation,
    ReservationHistory,
    ReservationSource,
    ReservationStatus,
    RestaurantTable,
    StaffProfile,
)

User = get_user_model()


class Command(BaseCommand):
    help = "Create realistic, repeatable MAISON demo menu, staff, tables, reservations and orders."

    @transaction.atomic
    def handle(self, *args, **options):
        categories = {}
        for title, slug, order in [
            ("Основное меню", "main", 1),
            ("Закуски", "starters", 2),
            ("Рыба и морепродукты", "seafood", 3),
        ]:
            category, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={"title": title, "sort_order": order, "is_active": True},
            )
            categories[slug] = category

        dishes = {}
        dish_data = [
            ("Филе миньон", "file-minion", 1890, "Хит", "hot", "Говядина, сливочное масло. Аллерген: молочные продукты.", "main"),
            ("Тартар из говядины", "tartar-iz-govyadiny", 990, "Для двоих", "cold", "Говядина, каперсы, яичный желток. Аллерген: яйца.", "starters"),
            ("Лосось на гриле", "losos-na-grile", 1590, "", "hot", "Лосось, лимон, сезонные овощи. Аллерген: рыба.", "seafood"),
            ("Салат с томатами", "salat-s-tomatami", 790, "Для двоих", "cold", "Томаты, зелень, сыр. Аллерген: молочные продукты.", "starters"),
            ("Шоколадный фондан", "shokoladny-fondan", 650, "Хит", "hot", "Шоколад, яйцо, пшеничная мука. Аллергены: яйца, глютен.", "main"),
            ("Суп дня", "sup-dnya", 1110, "", "hot", "Сезонные овощи, сливки. Аллерген: молочные продукты.", "main"),
        ]
        for title, slug, price, badge, station, composition, category_slug in dish_data:
            dish, _ = Dish.objects.update_or_create(
                slug=slug,
                defaults={
                    "category": categories[category_slug],
                    "title": title,
                    "price": price,
                    "badge": badge,
                    "kitchen_station": station,
                    "allergens_and_composition": composition,
                    "description": f"{title} от шеф-повара MAISON.",
                    "is_featured": slug in ["file-minion", "tartar-iz-govyadiny", "losos-na-grile"],
                    "is_available": True,
                },
            )
            dishes[slug] = dish

        staff = {}
        users = [
            ("owner@restaurant.com", "Владелец", "Ресторана", "owner", True, "MAISON_OWNER_PASSWORD"),
            ("adminka@restaurant.com", "Алина", "Орлова", "admin", True, "MAISON_ADMIN_PASSWORD"),
            ("waitress@restaurant.kg", "Данияр", "Беков", "waiter", False, "MAISON_WAITER_PASSWORD"),
            ("chef@restaurant.com", "Руслан", "Ким", "kitchen", False, "MAISON_KITCHEN_PASSWORD"),
        ]
        for email, first_name, last_name, role, is_admin, password_setting in users:
            password = config(password_setting, default="")
            if not password:
                raise CommandError(f"Set {password_setting} before running seed_maison.")
            user, _ = User.objects.update_or_create(
                email__iexact=email,
                defaults={
                    "username": email,
                    "email": email.lower(),
                    "first_name": first_name,
                    "last_name": last_name,
                    "is_staff": is_admin,
                    "is_superuser": is_admin,
                    "is_active": True,
                },
            )
            user.email = email.lower()
            user.first_name = first_name
            user.last_name = last_name
            user.is_staff = is_admin
            user.is_superuser = is_admin
            user.is_active = True
            user.set_password(password)
            user.save()
            StaffProfile.objects.update_or_create(
                user=user,
                defaults={"role": role, "is_on_shift": True, "shift_name": "Вечерняя смена", "phone": ""},
            )
            staff[role] = user

        tables = {}
        for number in range(1, 13):
            code = f"T{number:02d}"
            table, _ = RestaurantTable.objects.update_or_create(
                code=code,
                defaults={
                    "hall": "Основной зал",
                    "capacity": 4 if number % 3 else 6,
                    "is_active": True,
                    "waiter": staff["waiter"] if code in ["T04", "T06", "T09"] else None,
                },
            )
            tables[code] = table

        today = timezone.localdate()
        for serial in range(1, 24):
            is_today = serial <= 17
            reservation_date = today if is_today else today - timedelta(days=serial % 5 + 1)
            code = f"Б-{serial:03d}"
            reservation, _ = Reservation.objects.update_or_create(
                code=code,
                defaults={
                    "guest_name": f"Гость MAISON {serial:02d}",
                    "phone": f"+996555000{serial:03d}",
                    "date": reservation_date,
                    "time": time(16 + serial // 12, (serial % 12) * 5) if is_today else time(19, 0),
                    "duration_minutes": 120,
                    "guests_count": 2 + serial % 3,
                    "source": ReservationSource.PHONE,
                    "status": (
                        ReservationStatus.CONFIRMED if serial % 2 else ReservationStatus.PENDING
                    ) if is_today else ReservationStatus.COMPLETED,
                    "table": None if is_today else tables[f"T{serial % 12 + 1:02d}"],
                    "assigned_to": staff["waiter"],
                    "created_by": staff["admin"],
                },
            )
            ReservationHistory.objects.get_or_create(
                reservation=reservation, action="created", defaults={"actor": staff["admin"], "details": {"seeded": True}}
            )

        reservation, _ = Reservation.objects.update_or_create(
            code="Б-024",
            defaults={
                "guest_name": "Мария Иванова",
                "phone": "+996555123456",
                "email": "maria@example.com",
                "date": today,
                "time": time(20, 0),
                "duration_minutes": 120,
                "guests_count": 4,
                "source": ReservationSource.PHONE,
                "status": ReservationStatus.CONFIRMED,
                "table": tables["T03"],
                "notes": "Столик у окна. Аллергия на орехи.",
                "assigned_to": staff["waiter"],
                "created_by": staff["admin"],
            },
        )
        ReservationHistory.objects.get_or_create(
            reservation=reservation,
            action="created",
            defaults={"actor": staff["admin"], "details": {"source": "phone", "seeded": True}},
        )

        order_statuses = [
            OrderStatus.COMPLETED,
            OrderStatus.COMPLETED,
            OrderStatus.COMPLETED,
            OrderStatus.PREPARING,
            OrderStatus.NEW,
            OrderStatus.READY,
            OrderStatus.PREPARING,
            OrderStatus.NEW,
            OrderStatus.NEW,
            OrderStatus.PREPARING,
        ] + [OrderStatus.COMPLETED] * 50
        item_status_by_order = {
            OrderStatus.COMPLETED: OrderItemStatus.SERVED,
            OrderStatus.PREPARING: OrderItemStatus.PREPARING,
            OrderStatus.NEW: OrderItemStatus.NEW,
            OrderStatus.READY: OrderItemStatus.READY,
        }
        for offset, number in enumerate(range(1038, 1098)):
            table = tables[f"T{offset % 12 + 1:02d}"]
            state = order_statuses[offset]
            created_at = timezone.now() - timedelta(minutes=15 + offset * 3)
            order, _ = Order.objects.update_or_create(
                number=number,
                defaults={
                    "order_type": OrderType.DINE_IN if offset % 3 else OrderType.TAKEAWAY,
                    "status": state,
                    "table": table if offset < 10 else None,
                    "waiter": staff["waiter"],
                    "guests_count": 1,
                    "comment": "Средняя прожарка" if offset == 4 else "",
                    "created_at": created_at,
                    "paid_at": created_at + timedelta(minutes=1),
                    "payment_method": "card" if state == OrderStatus.COMPLETED else "",
                },
            )
            item_state = item_status_by_order[state]
            for dish in [dishes["file-minion"], dishes["sup-dnya"]]:
                OrderItem.objects.update_or_create(
                    order=order,
                    dish=dish,
                    defaults={
                        "title": dish.title,
                        "quantity": 1,
                        "unit_price": dish.price,
                        "kitchen_station": dish.kitchen_station,
                        "note": "Без орехов" if offset == 4 else "",
                        "status": item_state,
                        "started_at": created_at if item_state in [OrderItemStatus.PREPARING, OrderItemStatus.READY, OrderItemStatus.SERVED] else None,
                        "ready_at": created_at + timedelta(minutes=8) if item_state in [OrderItemStatus.READY, OrderItemStatus.SERVED] else None,
                        "served_at": created_at + timedelta(minutes=10) if item_state == OrderItemStatus.SERVED else None,
                    },
                )
            order.items.exclude(dish__in=[dishes["file-minion"], dishes["sup-dnya"]]).delete()
            order.subtotal = sum(item.quantity * item.unit_price for item in order.items.all())
            order.total = order.subtotal
            order.save(update_fields=["subtotal", "total"])
            OrderHistory.objects.get_or_create(
                order=order, action="created", defaults={"actor": staff["waiter"], "details": {"seeded": True}}
            )

        self.stdout.write(self.style.SUCCESS("MAISON demo data ready."))
