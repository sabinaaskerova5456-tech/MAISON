from django.conf import settings
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    OWNER = "owner", "Владелец"
    ADMIN = "admin", "Admin"
    WAITER = "waiter", "Waiter"
    KITCHEN = "kitchen", "Kitchen"


class StaffProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="staff_profile")
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.WAITER)
    phone = models.CharField(max_length=32, blank=True)
    is_on_shift = models.BooleanField(default=False)
    shift_name = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.role})"


class Category(models.Model):
    title = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "title"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.title


class KitchenStation(models.TextChoices):
    HOT = "hot", "Hot"
    COLD = "cold", "Cold"


class Dish(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="dishes")
    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    description = models.TextField(blank=True)
    price = models.PositiveIntegerField(help_text="Price in Kyrgyz som.")
    badge = models.CharField(max_length=60, blank=True)
    allergens_and_composition = models.TextField(blank=True)
    kitchen_station = models.CharField(max_length=8, choices=KitchenStation.choices, default=KitchenStation.HOT)
    is_featured = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)
    image_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category__sort_order", "title"]

    def __str__(self):
        return self.title


class RestaurantTable(models.Model):
    code = models.CharField(max_length=8, unique=True)
    hall = models.CharField(max_length=80, default="Основной зал")
    capacity = models.PositiveSmallIntegerField(default=2)
    waiter = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_tables"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.code


class ReservationStatus(models.TextChoices):
    PENDING = "pending", "Ожидает"
    CONFIRMED = "confirmed", "Подтверждено"
    ARRIVED = "arrived", "Гость пришёл"
    SEATED = "seated", "В зале"
    COMPLETED = "completed", "Завершено"
    CANCELLED = "cancelled", "Отменено"


class ReservationSource(models.TextChoices):
    PHONE = "phone", "По телефону"
    WEBSITE = "website", "Сайт"
    WALK_IN = "walk_in", "Лично"
    SOCIAL = "social", "Социальные сети"


class Reservation(models.Model):
    code = models.CharField(max_length=16, unique=True, blank=True)
    guest_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    date = models.DateField()
    time = models.TimeField()
    duration_minutes = models.PositiveSmallIntegerField(default=120)
    guests_count = models.PositiveSmallIntegerField(default=2)
    source = models.CharField(max_length=16, choices=ReservationSource.choices, default=ReservationSource.PHONE)
    status = models.CharField(max_length=16, choices=ReservationStatus.choices, default=ReservationStatus.PENDING)
    table = models.ForeignKey(RestaurantTable, null=True, blank=True, on_delete=models.SET_NULL, related_name="reservations")
    notes = models.TextField(blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_reservations"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_reservations"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date", "time", "id"]
        indexes = [models.Index(fields=["date", "status"])]

    def save(self, *args, **kwargs):
        if not self.code:
            is_new = self.pk is None
            super().save(*args, **kwargs)
            if is_new:
                self.code = f"Б-{self.pk:03d}"
                super().save(update_fields=["code"])
            return
        super().save(*args, **kwargs)

    def __str__(self):
        return self.code


class ReservationHistory(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="history")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class OrderType(models.TextChoices):
    DINE_IN = "dine_in", "В зале"
    TAKEAWAY = "takeaway", "С собой"
    DELIVERY = "delivery", "Доставка"


class OrderStatus(models.TextChoices):
    NEW = "new", "Новый"
    PREPARING = "preparing", "Готовится"
    READY = "ready", "Готов"
    COMPLETED = "completed", "Завершён"
    CANCELLED = "cancelled", "Отменён"


class Order(models.Model):
    number = models.PositiveIntegerField(unique=True, null=True, blank=True)
    order_type = models.CharField(max_length=12, choices=OrderType.choices, default=OrderType.DINE_IN)
    status = models.CharField(max_length=16, choices=OrderStatus.choices, default=OrderStatus.NEW)
    table = models.ForeignKey(RestaurantTable, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    reservation = models.ForeignKey(Reservation, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    waiter = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders"
    )
    guests_count = models.PositiveSmallIntegerField(default=1)
    comment = models.TextField(blank=True)
    subtotal = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    payment_method = models.CharField(max_length=24, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def save(self, *args, **kwargs):
        if self.number is None:
            is_new = self.pk is None
            super().save(*args, **kwargs)
            if is_new:
                self.number = self.pk + 1037
                super().save(update_fields=["number"])
            return
        super().save(*args, **kwargs)

    def __str__(self):
        return f"№{self.number}"


class OrderItemStatus(models.TextChoices):
    NEW = "new", "Новый"
    PREPARING = "preparing", "Готовится"
    READY = "ready", "Готов"
    SERVED = "served", "Подан"
    CANCELLED = "cancelled", "Отменён"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    dish = models.ForeignKey(Dish, null=True, blank=True, on_delete=models.SET_NULL, related_name="order_items")
    title = models.CharField(max_length=160)
    quantity = models.PositiveSmallIntegerField(default=1)
    unit_price = models.PositiveIntegerField()
    kitchen_station = models.CharField(max_length=8, choices=KitchenStation.choices, default=KitchenStation.HOT)
    note = models.CharField(max_length=240, blank=True)
    status = models.CharField(max_length=16, choices=OrderItemStatus.choices, default=OrderItemStatus.NEW)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    served_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]


class OrderHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
