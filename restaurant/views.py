from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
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
    ReservationStatus,
    RestaurantTable,
)
from .permissions import IsAdmin, IsAdminOrKitchen, IsAdminOrWaiter, PublicReadAdminWrite, has_role
from .serializers import (
    CategorySerializer,
    CreateOrderSerializer,
    DishSerializer,
    AddOrderItemsInputSerializer,
    AssignGuestInputSerializer,
    ForgotPasswordInputSerializer,
    LoginInputSerializer,
    MarkServedInputSerializer,
    OrderCommentInputSerializer,
    OrderItemSerializer,
    OrderSerializer,
    PaymentInputSerializer,
    ReservationSerializer,
    ResetPasswordInputSerializer,
    StaffSerializer,
    TableSerializer,
    TransferTableInputSerializer,
)

User = get_user_model()
ACTIVE_ORDER_STATUSES = [OrderStatus.NEW, OrderStatus.PREPARING, OrderStatus.READY]
def record_reservation(reservation, actor, action, details=None):
    ReservationHistory.objects.create(reservation=reservation, actor=actor, action=action, details=details or {})


def record_order(order, actor, action, details=None):
    OrderHistory.objects.create(order=order, actor=actor, action=action, details=details or {})


def refresh_order_totals(order):
    subtotal = sum(item.quantity * item.unit_price for item in order.items.exclude(status=OrderItemStatus.CANCELLED))
    order.subtotal = subtotal
    order.total = subtotal
    order.save(update_fields=["subtotal", "total", "updated_at"])


def refresh_order_status(order):
    items = list(order.items.exclude(status=OrderItemStatus.CANCELLED).values_list("status", flat=True))
    if not items:
        return
    if all(value == OrderItemStatus.SERVED for value in items):
        order.status = OrderStatus.COMPLETED
    elif any(value == OrderItemStatus.PREPARING for value in items):
        order.status = OrderStatus.PREPARING
    elif all(value in [OrderItemStatus.READY, OrderItemStatus.SERVED] for value in items):
        order.status = OrderStatus.READY
    else:
        order.status = OrderStatus.NEW
    order.save(update_fields=["status", "updated_at"])


def add_order_items(order, items):
    for item_data in items:
        dish = get_object_or_404(Dish, pk=item_data["dish_id"], is_available=True)
        OrderItem.objects.create(
            order=order,
            dish=dish,
            title=dish.title,
            quantity=item_data["quantity"],
            unit_price=dish.price,
            kitchen_station=dish.kitchen_station,
            note=item_data.get("note", ""),
        )
    refresh_order_totals(order)
    if order.status in [OrderStatus.COMPLETED, OrderStatus.CANCELLED]:
        order.status = OrderStatus.NEW
        order.save(update_fields=["status", "updated_at"])


class HealthView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=["Health"], responses={200: OpenApiTypes.OBJECT}, operation_id="health_check")
    def get(self, request):
        return Response({"status": "ok"})


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [PublicReadAdminWrite]

    def get_queryset(self):
        queryset = Category.objects.all()
        if not has_role(self.request.user, "admin"):
            queryset = queryset.filter(is_active=True)
        return queryset


class DishViewSet(viewsets.ModelViewSet):
    serializer_class = DishSerializer
    permission_classes = [PublicReadAdminWrite]

    def get_queryset(self):
        queryset = Dish.objects.select_related("category").all()
        if not has_role(self.request.user, "admin"):
            queryset = queryset.filter(is_available=True, category__is_active=True)
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)
        featured = self.request.query_params.get("is_featured")
        if featured is not None:
            queryset = queryset.filter(is_featured=featured.lower() in ["true", "1", "yes"])
        station = self.request.query_params.get("kitchen_station")
        if station:
            queryset = queryset.filter(kitchen_station=station)
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(description__icontains=search) | Q(slug__icontains=search)
            )
        return queryset


class StaffTokenView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        tags=["Authentication"],
        request=LoginInputSerializer,
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
        examples=[
            OpenApiExample(
                "Waiter login",
                value={"email": "waitress@restaurant.kg", "password": "<configured-password>"},
                request_only=True,
            ),
            OpenApiExample(
                "Owner login",
                value={"email": "owner@restaurant.com", "password": "<MAISON_OWNER_PASSWORD>"},
                request_only=True,
                description="The seeded owner account password is configured with MAISON_OWNER_PASSWORD.",
            ),
        ],
        operation_id="staff_login",
    )
    def post(self, request):
        email = str(request.data.get("email") or "").strip().lower()
        username = str(request.data.get("username") or "").strip().lower()
        identifier = email or username
        password = request.data.get("password", "")
        if not identifier or not isinstance(password, str) or not password:
            return Response({"detail": "Invalid email or password."}, status=status.HTTP_400_BAD_REQUEST)
        candidates = User.objects.filter(is_active=True).filter(
            Q(email__iexact=identifier) | Q(username__iexact=identifier)
        ).order_by("id")
        user = next(
            (
                candidate
                for candidate in candidates
                if hasattr(candidate, "staff_profile") and candidate.check_password(password)
            ),
            None,
        )
        if not user or not hasattr(user, "staff_profile"):
            return Response({"detail": "Invalid email or password."}, status=status.HTTP_400_BAD_REQUEST)
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": StaffSerializer(user.staff_profile).data,
            }
        )


class StaffMeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Authentication"], responses={200: StaffSerializer}, operation_id="staff_me")
    def get(self, request):
        if not hasattr(request.user, "staff_profile"):
            return Response({"detail": "Staff profile not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(StaffSerializer(request.user.staff_profile).data)


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        tags=["Authentication"],
        request=ForgotPasswordInputSerializer,
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
        operation_id="forgot_password",
    )
    def post(self, request):
        email = str(request.data.get("email", "")).strip()
        if not email:
            raise ValidationError({"email": "This field is required."})
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            reset_url = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
            send_mail(
                "MAISON password reset",
                f"Use this link to reset your staff password: {reset_url}",
                None,
                [user.email],
                fail_silently=False,
            )
        return Response({"detail": "If the account exists, password reset instructions have been sent."})


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        tags=["Authentication"],
        request=ResetPasswordInputSerializer,
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
        operation_id="reset_password",
    )
    def post(self, request):
        uid = request.data.get("uid", "")
        token = request.data.get("token", "")
        password = request.data.get("new_password", "")
        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id, is_active=True)
        except (TypeError, ValueError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
            user = None
        if not user or not token or not default_token_generator.check_token(user, token):
            raise ValidationError({"detail": "The reset link is invalid or expired."})
        try:
            validate_password(password, user)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": list(exc.messages)}) from exc
        user.set_password(password)
        user.save(update_fields=["password"])
        return Response({"detail": "Password has been reset."})


class PublicReservationInput(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        tags=["Reservations"],
        request=ReservationSerializer,
        responses={201: ReservationSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="create_public_reservation",
    )
    def post(self, request):
        allowed_fields = [
            "guest_name", "phone", "email", "date", "time", "duration_minutes", "guests_count", "notes"
        ]
        payload = {key: request.data[key] for key in allowed_fields if key in request.data}
        payload.update({"source": "website", "status": ReservationStatus.PENDING})
        serializer = ReservationSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        reservation = serializer.save(table=None, assigned_to=None, created_by=None)
        record_reservation(reservation, None, "created", {"source": "website"})
        return Response(ReservationSerializer(reservation).data, status=status.HTTP_201_CREATED)


class ReservationListCreateView(APIView):
    permission_classes = [IsAdminOrWaiter]

    def get_permissions(self):
        if self.request.method == "POST":
            return [AllowAny()]
        return super().get_permissions()

    @extend_schema(
        tags=["Reservations"],
        responses={200: OpenApiTypes.OBJECT},
        operation_id="list_reservations",
    )
    def get(self, request):
        queryset = Reservation.objects.select_related("table", "assigned_to")
        date_value = request.query_params.get("date")
        if date_value:
            parsed = parse_date(date_value)
            if not parsed:
                raise ValidationError({"date": "Use YYYY-MM-DD."})
            queryset = queryset.filter(date=parsed)
        status_value = request.query_params.get("status")
        if status_value:
            if status_value not in ReservationStatus.values:
                raise ValidationError({"status": f"Choose from: {', '.join(ReservationStatus.values)}."})
            queryset = queryset.filter(status=status_value)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(Q(guest_name__icontains=search) | Q(phone__icontains=search) | Q(code__icontains=search))
        today = timezone.localdate()
        today_reservations = Reservation.objects.filter(date=today)
        nearest = queryset.filter(date=today, time__gte=timezone.localtime().time()).order_by("time").first()
        return Response(
            {
                "summary": {
                    "total": today_reservations.count(),
                    "nearest_time": nearest.time.strftime("%H:%M") if nearest else None,
                    "awaiting_confirmation": today_reservations.filter(status=ReservationStatus.PENDING).count(),
                },
                "results": ReservationSerializer(queryset, many=True).data,
            }
        )

    @extend_schema(
        tags=["Reservations"],
        request=ReservationSerializer,
        responses={201: ReservationSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="create_reservation",
    )
    def post(self, request):
        payload = request.data.copy()
        if not request.user.is_authenticated:
            payload["source"] = "website"
            payload["status"] = ReservationStatus.PENDING
        serializer = ReservationSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        reservation = serializer.save(
            created_by=request.user if request.user.is_authenticated else None,
            assigned_to=serializer.validated_data.get("assigned_to") or (
                request.user if request.user.is_authenticated else None
            ),
        )
        record_reservation(
            reservation,
            request.user if request.user.is_authenticated else None,
            "created",
            {"status": reservation.status},
        )
        return Response(ReservationSerializer(reservation).data, status=status.HTTP_201_CREATED)


class ReservationDetailView(APIView):
    permission_classes = [IsAdminOrWaiter]

    def get_object(self, pk):
        return get_object_or_404(Reservation.objects.select_related("table", "assigned_to"), pk=pk)

    @extend_schema(
        tags=["Reservations"],
        responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
        operation_id="retrieve_reservation",
    )
    def get(self, request, pk):
        reservation = self.get_object(pk)
        data = ReservationSerializer(reservation).data
        data["guest_visit_history"] = ReservationSerializer(
            Reservation.objects.filter(phone=reservation.phone, status=ReservationStatus.COMPLETED)
            .exclude(pk=reservation.pk)
            .order_by("-date", "-time")[:10],
            many=True,
        ).data
        return Response(data)

    @extend_schema(
        tags=["Reservations"],
        request=ReservationSerializer,
        responses={200: ReservationSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="update_reservation",
    )
    @transaction.atomic
    def patch(self, request, pk):
        reservation = self.get_object(pk)
        before = {key: getattr(reservation, key) for key in ["status", "table_id", "guest_name", "phone", "date", "time", "guests_count", "notes", "assigned_to_id"]}
        serializer = ReservationSerializer(reservation, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        reservation = serializer.save()
        after = {key: getattr(reservation, key) for key in before}
        changes = {key: {"from": str(before[key]), "to": str(after[key])} for key in before if before[key] != after[key]}
        if changes:
            record_reservation(reservation, request.user, "updated", changes)
        return Response(ReservationSerializer(reservation).data)

    @extend_schema(tags=["Reservations"], responses={204: None}, operation_id="cancel_reservation")
    @transaction.atomic
    def delete(self, request, pk):
        reservation = self.get_object(pk)
        if reservation.status != ReservationStatus.CANCELLED:
            reservation.status = ReservationStatus.CANCELLED
            reservation.save(update_fields=["status", "updated_at"])
            record_reservation(reservation, request.user, "cancelled", {"reason": "deleted via API"})
        return Response(status=status.HTTP_204_NO_CONTENT)


class TableListView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(tags=["Tables"], responses={200: OpenApiTypes.OBJECT}, operation_id="list_tables")
    def get(self, request):
        queryset = RestaurantTable.objects.filter(is_active=True).select_related("waiter")
        serializer = TableSerializer(queryset, many=True, context={"today": timezone.localdate()})
        return Response({"results": serializer.data})


class TableAssignView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Tables"],
        request=AssignGuestInputSerializer,
        responses={201: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
        operation_id="assign_guest_to_table",
    )
    @transaction.atomic
    def post(self, request, pk):
        table = get_object_or_404(RestaurantTable.objects.select_for_update(), pk=pk, is_active=True)
        if Order.objects.filter(table=table, status__in=ACTIVE_ORDER_STATUSES).exists():
            raise ValidationError({"table": "This table already has an active order."})
        reservation_id = request.data.get("reservation_id")
        if reservation_id:
            reservation = get_object_or_404(Reservation.objects.select_for_update(), pk=reservation_id)
            if reservation.status not in [ReservationStatus.CONFIRMED, ReservationStatus.ARRIVED, ReservationStatus.PENDING]:
                raise ValidationError({"reservation_id": "This reservation cannot be seated."})
            if reservation.table_id and reservation.table_id != table.id:
                raise ValidationError({"reservation_id": "Reservation is assigned to another table."})
            reservation.table = table
            reservation.status = ReservationStatus.SEATED
            reservation.save(update_fields=["table", "status", "updated_at"])
            order = Order.objects.create(
                order_type=OrderType.DINE_IN,
                table=table,
                reservation=reservation,
                waiter=request.user,
                guests_count=reservation.guests_count,
            )
            record_reservation(reservation, request.user, "seated", {"table": table.code, "order_id": order.id})
        else:
            guests_count = request.data.get("guests_count", 1)
            try:
                guests_count = int(guests_count)
            except (TypeError, ValueError):
                raise ValidationError({"guests_count": "Enter a whole number."})
            if not 1 <= guests_count <= table.capacity:
                raise ValidationError({"guests_count": f"Must be between 1 and table capacity ({table.capacity})."})
            order = Order.objects.create(
                order_type=OrderType.DINE_IN,
                table=table,
                waiter=request.user,
                guests_count=guests_count,
            )
        table.waiter = request.user
        table.save(update_fields=["waiter"])
        record_order(order, request.user, "created", {"table": table.code})
        return Response({"table": TableSerializer(table, context={"today": timezone.localdate()}).data, "order": OrderSerializer(order).data}, status=status.HTTP_201_CREATED)


class TableReleaseView(APIView):
    permission_classes = [IsAdminOrWaiter]
    serializer_class = TableSerializer

    @extend_schema(
        tags=["Tables"],
        responses={200: TableSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="release_table",
    )
    @transaction.atomic
    def post(self, request, pk):
        table = get_object_or_404(RestaurantTable.objects.select_for_update(), pk=pk)
        if Order.objects.filter(table=table, status__in=ACTIVE_ORDER_STATUSES).exists():
            raise ValidationError({"table": "Complete or transfer the active order before releasing this table."})
        seated_reservations = Reservation.objects.filter(table=table, status=ReservationStatus.SEATED)
        for reservation in seated_reservations:
            reservation.status = ReservationStatus.COMPLETED
            reservation.save(update_fields=["status", "updated_at"])
            record_reservation(reservation, request.user, "completed", {"table_released": table.code})
        table.waiter = None
        table.save(update_fields=["waiter"])
        return Response(TableSerializer(table, context={"today": timezone.localdate()}).data)


class OrderListCreateView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Orders"],
        responses={200: OpenApiTypes.OBJECT},
        operation_id="list_orders",
    )
    def get(self, request):
        queryset = Order.objects.select_related("table", "waiter").prefetch_related("items", "history")
        status_value = request.query_params.get("status")
        if status_value == "active":
            queryset = queryset.filter(status__in=ACTIVE_ORDER_STATUSES)
        elif status_value:
            if status_value not in OrderStatus.values:
                raise ValidationError({"status": f"Choose from: {', '.join(OrderStatus.values)}."})
            queryset = queryset.filter(status=status_value)
        order_type = request.query_params.get("order_type")
        if order_type:
            if order_type not in OrderType.values:
                raise ValidationError({"order_type": f"Choose from: {', '.join(OrderType.values)}."})
            queryset = queryset.filter(order_type=order_type)
        search = request.query_params.get("search", "").strip()
        if search:
            digits = "".join(char for char in search if char.isdigit())
            query = Q(comment__icontains=search) | Q(table__code__icontains=search)
            if digits:
                query |= Q(number=int(digits))
            queryset = queryset.filter(query)
        counts = Order.objects.aggregate(
            active=Count("id", filter=Q(status__in=ACTIVE_ORDER_STATUSES)),
            new=Count("id", filter=Q(status=OrderStatus.NEW)),
            preparing=Count("id", filter=Q(status=OrderStatus.PREPARING)),
            ready=Count("id", filter=Q(status=OrderStatus.READY)),
        )
        return Response({"summary": counts, "results": OrderSerializer(queryset, many=True).data})

    @extend_schema(
        tags=["Orders"],
        request=CreateOrderSerializer,
        responses={201: OrderSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="create_order",
        examples=[
            OpenApiExample(
                "Dine-in order",
                value={
                    "order_type": "dine_in",
                    "table_id": 4,
                    "guests_count": 2,
                    "items": [{"dish_id": 1, "quantity": 1, "note": "Средняя прожарка"}],
                },
                request_only=True,
            )
        ],
    )
    @transaction.atomic
    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        table = get_object_or_404(RestaurantTable, pk=payload["table_id"], is_active=True) if payload.get("table_id") else None
        reservation = get_object_or_404(Reservation, pk=payload["reservation_id"]) if payload.get("reservation_id") else None
        if table and payload["order_type"] == OrderType.DINE_IN and Order.objects.filter(table=table, status__in=ACTIVE_ORDER_STATUSES).exists():
            raise ValidationError({"table_id": "This table already has an active order."})
        order = Order.objects.create(
            order_type=payload["order_type"],
            table=table,
            reservation=reservation,
            waiter=request.user,
            guests_count=payload["guests_count"],
            comment=payload.get("comment", ""),
        )
        add_order_items(order, payload["items"])
        record_order(order, request.user, "created", {"item_count": len(payload["items"])})
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDetailView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(tags=["Orders"], responses={200: OrderSerializer}, operation_id="retrieve_order")
    def get(self, request, pk):
        order = get_object_or_404(Order.objects.select_related("table", "waiter").prefetch_related("items", "history"), pk=pk)
        return Response(OrderSerializer(order).data)


class OrderAddItemsView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Orders"],
        request=AddOrderItemsInputSerializer,
        responses={200: OrderSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="add_order_items",
    )
    @transaction.atomic
    def post(self, request, pk):
        order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
        if order.paid_at or order.status == OrderStatus.CANCELLED:
            raise ValidationError({"order": "Items cannot be added to a paid or cancelled order."})
        items = request.data.get("items")
        serializer = CreateOrderSerializer(data={
            "items": items,
            "order_type": order.order_type,
            "guests_count": order.guests_count,
        })
        serializer.is_valid(raise_exception=True)
        add_order_items(order, serializer.validated_data["items"])
        record_order(order, request.user, "items_added", {"count": len(items)})
        return Response(OrderSerializer(order).data)


class OrderPayView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Orders"],
        request=PaymentInputSerializer,
        responses={200: OrderSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="pay_order",
    )
    @transaction.atomic
    def post(self, request, pk):
        order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
        if order.paid_at:
            raise ValidationError({"order": "This order has already been paid."})
        if order.status == OrderStatus.CANCELLED:
            raise ValidationError({"order": "Cancelled orders cannot be paid."})
        method = request.data.get("payment_method")
        if method not in ["cash", "card", "mobile"]:
            raise ValidationError({"payment_method": "Choose cash, card, or mobile."})
        order.payment_method = method
        order.paid_at = timezone.now()
        if order.status == OrderStatus.READY:
            order.status = OrderStatus.COMPLETED
        order.save(update_fields=["payment_method", "paid_at", "status", "updated_at"])
        record_order(order, request.user, "paid", {"payment_method": method, "total": order.total})
        return Response(OrderSerializer(order).data)


class OrderTransferTableView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Orders"],
        request=TransferTableInputSerializer,
        responses={200: OrderSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="transfer_order_table",
    )
    @transaction.atomic
    def patch(self, request, pk):
        order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
        if order.status in [OrderStatus.COMPLETED, OrderStatus.CANCELLED]:
            raise ValidationError({"order": "Completed or cancelled orders cannot be transferred."})
        table_id = request.data.get("table_id")
        table = get_object_or_404(RestaurantTable.objects.select_for_update(), pk=table_id, is_active=True)
        if Order.objects.filter(table=table, status__in=ACTIVE_ORDER_STATUSES).exclude(pk=order.pk).exists():
            raise ValidationError({"table_id": "The destination table is occupied."})
        previous = order.table.code if order.table else None
        previous_table = order.table
        order.table = table
        order.save(update_fields=["table", "updated_at"])
        if order.waiter_id and table.waiter_id is None:
            table.waiter = order.waiter
            table.save(update_fields=["waiter"])
        if previous_table and previous_table.id != table.id and not Order.objects.filter(
            table=previous_table, status__in=ACTIVE_ORDER_STATUSES
        ).exclude(pk=order.pk).exists():
            previous_table.waiter = None
            previous_table.save(update_fields=["waiter"])
        record_order(order, request.user, "table_transferred", {"from": previous, "to": table.code})
        return Response(OrderSerializer(order).data)


class OrderCommentView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Orders"],
        request=OrderCommentInputSerializer,
        responses={200: OrderSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="add_order_comment",
    )
    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        comment = str(request.data.get("comment", "")).strip()
        if not comment:
            raise ValidationError({"comment": "This field is required."})
        if len(comment) > 2000:
            raise ValidationError({"comment": "Ensure this field has no more than 2000 characters."})
        order.comment = f"{order.comment}\n{comment}".strip()
        order.save(update_fields=["comment", "updated_at"])
        record_order(order, request.user, "comment_added", {"comment": comment})
        return Response(OrderSerializer(order).data)


class WaiterMyTablesView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Waiter"],
        responses={200: OpenApiTypes.OBJECT},
        operation_id="waiter_my_tables",
    )
    def get(self, request):
        tables = RestaurantTable.objects.filter(is_active=True, waiter=request.user).prefetch_related("orders__items")
        data = []
        ready_items = 0
        active_orders = 0
        for table in tables:
            orders = list(table.orders.filter(status__in=ACTIVE_ORDER_STATUSES).order_by("-created_at"))
            active_orders += len(orders)
            order_data = OrderSerializer(orders, many=True).data
            ready_items += sum(item.status == OrderItemStatus.READY for order in orders for item in order.items.all())
            data.append({"table": TableSerializer(table, context={"today": timezone.localdate()}).data, "orders": order_data})
        return Response({"summary": {"tables": len(data), "active_orders": active_orders, "ready_items": ready_items}, "results": data})


class WaiterMarkServedView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Waiter"],
        request=MarkServedInputSerializer,
        responses={200: OrderSerializer, 400: OpenApiTypes.OBJECT},
        operation_id="waiter_mark_order_served",
    )
    @transaction.atomic
    def post(self, request, pk):
        order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
        if not has_role(request.user, "admin") and order.waiter_id != request.user.id:
            raise ValidationError({"order": "You can only mark orders assigned to you as served."})
        item_ids = request.data.get("item_ids")
        ready_items = order.items.filter(status=OrderItemStatus.READY)
        if item_ids is not None:
            if not isinstance(item_ids, list) or not item_ids:
                raise ValidationError({"item_ids": "Provide a non-empty array of item IDs."})
            ready_items = ready_items.filter(id__in=item_ids)
            if ready_items.count() != len(set(item_ids)):
                raise ValidationError({"item_ids": "Every selected item must be ready and belong to this order."})
        count = ready_items.update(status=OrderItemStatus.SERVED, served_at=timezone.now())
        if not count:
            raise ValidationError({"items": "There are no ready items to serve."})
        refresh_order_status(order)
        if order.paid_at and not order.items.exclude(status__in=[OrderItemStatus.SERVED, OrderItemStatus.CANCELLED]).exists():
            order.status = OrderStatus.COMPLETED
            order.save(update_fields=["status", "updated_at"])
        record_order(order, request.user, "items_served", {"count": count})
        return Response(OrderSerializer(order).data)


class KitchenQueueView(APIView):
    permission_classes = [IsAdminOrKitchen]

    @extend_schema(
        tags=["Kitchen"],
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
        operation_id="kitchen_queue",
    )
    def get(self, request):
        station = request.query_params.get("station", "all")
        if station not in ["all", "hot", "cold"]:
            raise ValidationError({"station": "Choose all, hot, or cold."})
        queryset = OrderItem.objects.filter(status__in=[
            OrderItemStatus.NEW, OrderItemStatus.PREPARING, OrderItemStatus.READY
        ]).select_related("order", "order__table").order_by("created_at")
        if station != "all":
            queryset = queryset.filter(kitchen_station=station)
        now = timezone.now()
        buckets = {"new": [], "preparing": [], "ready": []}
        for item in queryset:
            payload = OrderItemSerializer(item).data
            payload["order"] = {
                "id": item.order_id,
                "number": f"№{item.order.number}",
                "table": item.order.table.code if item.order.table else None,
                "order_type": item.order.order_type,
                "created_at": item.order.created_at,
            }
            payload["minutes_elapsed"] = max(0, int((now - item.created_at).total_seconds() // 60))
            buckets[item.status].append(payload)
        return Response({"station": station, **buckets})


class KitchenOrderActionView(APIView):
    permission_classes = [IsAdminOrKitchen]
    action_name = ""
    target_status = ""
    source_status = ""

    @extend_schema(
        tags=["Kitchen"],
        request=OpenApiTypes.OBJECT,
        responses={200: OrderSerializer, 400: OpenApiTypes.OBJECT},
    )
    @transaction.atomic
    def post(self, request, pk):
        order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
        candidates = order.items.filter(status=self.source_status)
        station = request.data.get("station", "all")
        if station not in ["all", "hot", "cold"]:
            raise ValidationError({"station": "Choose all, hot, or cold."})
        if station != "all":
            candidates = candidates.filter(kitchen_station=station)
        if not candidates.exists():
            raise ValidationError({"order": f"No {self.source_status} items to {self.action_name}."})
        now = timezone.now()
        updates = {"status": self.target_status}
        if self.target_status == OrderItemStatus.PREPARING:
            updates["started_at"] = now
        elif self.target_status == OrderItemStatus.READY:
            updates["ready_at"] = now
        count = candidates.update(**updates)
        refresh_order_status(order)
        record_order(order, request.user, self.action_name, {"item_count": count})
        return Response(OrderSerializer(order).data)


class KitchenStartView(KitchenOrderActionView):
    action_name = "preparation_started"
    source_status = OrderItemStatus.NEW
    target_status = OrderItemStatus.PREPARING


class KitchenReadyView(KitchenOrderActionView):
    action_name = "marked_ready"
    source_status = OrderItemStatus.PREPARING
    target_status = OrderItemStatus.READY


class ShiftOverviewView(APIView):
    permission_classes = [IsAdminOrWaiter]

    @extend_schema(
        tags=["Analytics"],
        responses={200: OpenApiTypes.OBJECT},
        operation_id="shift_overview",
    )
    def get(self, request):
        today = timezone.localdate()
        orders = Order.objects.filter(created_at__date=today)
        paid_orders = orders.filter(paid_at__isnull=False)
        tables_total = RestaurantTable.objects.filter(is_active=True).count()
        occupied = RestaurantTable.objects.filter(
            orders__status__in=ACTIVE_ORDER_STATUSES, is_active=True
        ).distinct().count()
        bookings = Reservation.objects.filter(date=today).exclude(status=ReservationStatus.CANCELLED)
        upcoming = bookings.filter(time__gte=timezone.localtime().time()).order_by("time")[:5]
        active_orders = Order.objects.filter(status__in=ACTIVE_ORDER_STATUSES).select_related("table").order_by("created_at")[:10]
        revenue = paid_orders.aggregate(total=Sum("total"))["total"] or 0
        paid_count = paid_orders.count()
        popular = list(
            OrderItem.objects.filter(order__in=paid_orders)
            .exclude(status=OrderItemStatus.CANCELLED)
            .values("title")
            .annotate(items_sold=Sum("quantity"), revenue=Sum(F("quantity") * F("unit_price")))
            .order_by("-items_sold")[:5]
        )
        return Response(
            {
                "shift": {"name": "Вечерняя смена", "date": today},
                "kpis": {
                    "revenue": revenue,
                    "orders": orders.count(),
                    "guests": orders.aggregate(total=Sum("guests_count"))["total"] or 0,
                    "reservations": bookings.count(),
                    "average_check": round(revenue / paid_count) if paid_count else 0,
                    "occupied_tables": occupied,
                    "total_tables": tables_total,
                },
                "table_occupancy": {"occupied": occupied, "total": tables_total, "free": max(tables_total - occupied, 0)},
                "upcoming_reservations": ReservationSerializer(upcoming, many=True).data,
                "active_orders": OrderSerializer(active_orders, many=True).data,
                "popular_dishes": popular,
                "order_status_counts": {
                    value: Order.objects.filter(created_at__date=today, status=value).count()
                    for value in OrderStatus.values
                },
            }
        )


class AnalyticsReportView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=["Analytics"],
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
        operation_id="analytics_report",
    )
    def get(self, request):
        today = timezone.localdate()
        period = request.query_params.get("period", "today")
        if period == "today":
            start = end = today
        elif period == "7d":
            start, end = today - timedelta(days=6), today
        elif period == "month":
            start, end = today.replace(day=1), today
        elif period == "custom":
            start, end = parse_date(request.query_params.get("start", "")), parse_date(request.query_params.get("end", ""))
            if not start or not end or end < start:
                raise ValidationError({"dates": "Provide valid start and end dates (YYYY-MM-DD), with end on or after start."})
        else:
            raise ValidationError({"period": "Choose today, 7d, month, or custom."})

        paid = Order.objects.filter(paid_at__date__gte=start, paid_at__date__lte=end)
        days = (end - start).days + 1
        previous_start, previous_end = start - timedelta(days=days), start - timedelta(days=1)
        previous = Order.objects.filter(paid_at__date__gte=previous_start, paid_at__date__lte=previous_end)
        revenue = paid.aggregate(total=Sum("total"))["total"] or 0
        previous_revenue = previous.aggregate(total=Sum("total"))["total"] or 0
        channels = []
        for value, label in OrderType.choices:
            count = paid.filter(order_type=value).count()
            amount = paid.filter(order_type=value).aggregate(total=Sum("total"))["total"] or 0
            channels.append({
                "order_type": value,
                "label": label,
                "orders": count,
                "revenue": amount,
                "percentage": round(amount * 100 / revenue, 1) if revenue else 0,
            })
        time_series = []
        for offset in range(days):
            day = start + timedelta(days=offset)
            day_orders = paid.filter(paid_at__date=day)
            time_series.append({
                "date": day,
                "revenue": day_orders.aggregate(total=Sum("total"))["total"] or 0,
                "orders": day_orders.count(),
            })
        popular = list(
            OrderItem.objects.filter(order__in=paid)
            .exclude(status=OrderItemStatus.CANCELLED)
            .values("title")
            .annotate(items_sold=Sum("quantity"), revenue=Sum(F("quantity") * F("unit_price")))
            .order_by("-items_sold")[:10]
        )
        return Response({
            "period": {"type": period, "start": start, "end": end},
            "revenue": revenue,
            "orders": paid.count(),
            "average_check": round(revenue / paid.count()) if paid.exists() else 0,
            "time_series": time_series,
            "channels": channels,
            "popular_dishes": popular,
            "comparison": {
                "previous_start": previous_start,
                "previous_end": previous_end,
                "revenue": previous_revenue,
                "revenue_change_percent": round((revenue - previous_revenue) * 100 / previous_revenue, 1) if previous_revenue else None,
                "orders": previous.count(),
            },
        })
