from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import (
    Category,
    Dish,
    Order,
    OrderHistory,
    OrderItem,
    Reservation,
    ReservationHistory,
    RestaurantTable,
    StaffProfile,
)

User = get_user_model()


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "title", "slug", "description", "sort_order", "is_active"]


class LoginInputSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    username = serializers.CharField(required=False)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if not attrs.get("email") and not attrs.get("username"):
            raise serializers.ValidationError("Provide email or username.")
        return attrs


class ForgotPasswordInputSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordInputSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)


class PaymentInputSerializer(serializers.Serializer):
    payment_method = serializers.ChoiceField(choices=["cash", "card", "mobile"])


class TransferTableInputSerializer(serializers.Serializer):
    table_id = serializers.IntegerField(min_value=1)


class OrderCommentInputSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=2000)


class AddOrderItemsInputSerializer(serializers.Serializer):
    items = serializers.ListField(child=serializers.DictField(), allow_empty=False)


class AssignGuestInputSerializer(serializers.Serializer):
    reservation_id = serializers.IntegerField(required=False, min_value=1)
    guests_count = serializers.IntegerField(required=False, min_value=1, max_value=50)


class MarkServedInputSerializer(serializers.Serializer):
    item_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, allow_empty=False
    )


class DishSerializer(serializers.ModelSerializer):
    category_title = serializers.CharField(source="category.title", read_only=True)

    class Meta:
        model = Dish
        fields = [
            "id", "category", "category_title", "title", "slug", "description", "price", "badge",
            "allergens_and_composition", "kitchen_station", "is_featured", "is_available", "image_url",
        ]


class StaffSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="user.id", read_only=True)
    name = serializers.SerializerMethodField()
    email = serializers.EmailField(source="user.email", read_only=True)
    role = serializers.CharField(read_only=True)
    is_on_shift = serializers.BooleanField(read_only=True)
    shift_name = serializers.CharField(read_only=True)
    phone = serializers.CharField(read_only=True)

    class Meta:
        model = StaffProfile
        fields = ["id", "name", "email", "role", "phone", "is_on_shift", "shift_name"]

    def get_name(self, obj) -> str:
        return obj.user.get_full_name() or obj.user.username


class ReservationHistorySerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = ReservationHistory
        fields = ["id", "action", "details", "actor_name", "created_at"]

    def get_actor_name(self, obj) -> str:
        return (obj.actor.get_full_name() or obj.actor.username) if obj.actor else "Гость"


class ReservationSerializer(serializers.ModelSerializer):
    table_code = serializers.CharField(source="table.code", read_only=True)
    assigned_to_name = serializers.SerializerMethodField()
    history = ReservationHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Reservation
        fields = [
            "id", "code", "guest_name", "phone", "email", "date", "time", "duration_minutes",
            "guests_count", "source", "status", "table", "table_code", "notes", "assigned_to",
            "assigned_to_name", "created_at", "updated_at", "history",
        ]
        read_only_fields = ["id", "code", "created_at", "updated_at"]

    def validate(self, attrs):
        table = attrs.get("table", getattr(self.instance, "table", None))
        guests_count = attrs.get("guests_count", getattr(self.instance, "guests_count", 1))
        if table and guests_count > table.capacity:
            raise serializers.ValidationError({"guests_count": f"Table {table.code} seats at most {table.capacity} guests."})
        booking_date = attrs.get("date", getattr(self.instance, "date", None))
        booking_time = attrs.get("time", getattr(self.instance, "time", None))
        duration = attrs.get("duration_minutes", getattr(self.instance, "duration_minutes", 120))
        status_value = attrs.get("status", getattr(self.instance, "status", "pending"))
        if table and booking_date and booking_time and status_value in ["pending", "confirmed", "arrived", "seated"]:
            start_minute = booking_time.hour * 60 + booking_time.minute
            end_minute = start_minute + duration
            conflicts = Reservation.objects.filter(
                table=table,
                date=booking_date,
                status__in=["pending", "confirmed", "arrived", "seated"],
            )
            if self.instance:
                conflicts = conflicts.exclude(pk=self.instance.pk)
            for existing in conflicts:
                existing_start = existing.time.hour * 60 + existing.time.minute
                existing_end = existing_start + existing.duration_minutes
                if start_minute < existing_end and existing_start < end_minute:
                    raise serializers.ValidationError({"table": f"Table {table.code} already has a booking during that time."})
        assignee = attrs.get("assigned_to", getattr(self.instance, "assigned_to", None))
        if assignee and not hasattr(assignee, "staff_profile"):
            raise serializers.ValidationError({"assigned_to": "The assignee must have a staff profile."})
        return attrs

    def get_assigned_to_name(self, obj) -> str:
        return (obj.assigned_to.get_full_name() or obj.assigned_to.username) if obj.assigned_to else None


class TableSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    active_order = serializers.SerializerMethodField()
    active_reservation = serializers.SerializerMethodField()
    waiter_id = serializers.IntegerField(read_only=True)
    waiter_name = serializers.SerializerMethodField()

    class Meta:
        model = RestaurantTable
        fields = [
            "id", "code", "hall", "capacity", "status", "active_order", "active_reservation",
            "waiter_id", "waiter_name",
        ]

    def get_status(self, obj) -> str:
        if obj.orders.filter(status__in=["new", "preparing", "ready"]).exists():
            return "occupied"
        today = self.context.get("today")
        reservations = obj.reservations.filter(status__in=["pending", "confirmed", "arrived", "seated"])
        if today:
            reservations = reservations.filter(date=today)
        if reservations.exists():
            return "reserved"
        return "free"

    def get_active_order(self, obj) -> dict | None:
        order = obj.orders.filter(status__in=["new", "preparing", "ready"]).order_by("-created_at").first()
        return {"id": order.id, "number": f"№{order.number}", "status": order.status} if order else None

    def get_active_reservation(self, obj) -> dict | None:
        reservations = obj.reservations.filter(
            status__in=["pending", "confirmed", "arrived", "seated"]
        )
        today = self.context.get("today")
        if today:
            reservations = reservations.filter(date=today)
        reservation = reservations.order_by("date", "time").first()
        return {"id": reservation.id, "code": reservation.code, "guest_name": reservation.guest_name} if reservation else None

    def get_waiter_name(self, obj) -> str:
        return (obj.waiter.get_full_name() or obj.waiter.username) if obj.waiter else None


class OrderItemSerializer(serializers.ModelSerializer):
    line_total = serializers.IntegerField(read_only=True)
    dish_id = serializers.IntegerField(source="dish.id", read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id", "dish_id", "title", "quantity", "unit_price", "line_total",
            "kitchen_station", "note", "status", "created_at", "started_at", "ready_at", "served_at",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["line_total"] = instance.quantity * instance.unit_price
        return data


class OrderHistorySerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = OrderHistory
        fields = ["id", "action", "details", "actor_name", "created_at"]

    def get_actor_name(self, obj) -> str:
        return (obj.actor.get_full_name() or obj.actor.username) if obj.actor else "Система"


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    table_code = serializers.CharField(source="table.code", read_only=True)
    waiter_name = serializers.SerializerMethodField()
    history = OrderHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id", "number", "order_type", "status", "table", "table_code", "reservation",
            "waiter", "waiter_name", "guests_count", "comment", "items", "subtotal", "total",
            "payment_method", "paid_at", "created_at", "updated_at", "history",
        ]

    def get_waiter_name(self, obj) -> str:
        return (obj.waiter.get_full_name() or obj.waiter.username) if obj.waiter else None


class OrderItemInputSerializer(serializers.Serializer):
    dish_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=99)
    note = serializers.CharField(required=False, allow_blank=True, max_length=240)


class CreateOrderSerializer(serializers.Serializer):
    order_type = serializers.ChoiceField(choices=["dine_in", "takeaway", "delivery"], default="dine_in")
    table_id = serializers.IntegerField(required=False, allow_null=True)
    reservation_id = serializers.IntegerField(required=False, allow_null=True)
    guests_count = serializers.IntegerField(min_value=1, max_value=50, default=1)
    comment = serializers.CharField(required=False, allow_blank=True)
    items = OrderItemInputSerializer(many=True, allow_empty=False)
