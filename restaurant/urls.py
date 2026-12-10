from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AnalyticsReportView,
    CategoryViewSet,
    DishViewSet,
    ForgotPasswordView,
    HealthView,
    KitchenQueueView,
    KitchenReadyView,
    KitchenStartView,
    OrderAddItemsView,
    OrderCommentView,
    OrderDetailView,
    OrderListCreateView,
    OrderPayView,
    OrderTransferTableView,
    PublicReservationInput,
    ReservationDetailView,
    ReservationListCreateView,
    ResetPasswordView,
    ShiftOverviewView,
    StaffMeView,
    StaffTokenView,
    TableAssignView,
    TableListView,
    TableReleaseView,
    WaiterMarkServedView,
    WaiterMyTablesView,
)

router = DefaultRouter()
router.register("menu/categories", CategoryViewSet, basename="menu-category")
router.register("menu/dishes", DishViewSet, basename="menu-dish")

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/login/", StaffTokenView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/me/", StaffMeView.as_view(), name="auth-me"),
    path("auth/forgot-password/", ForgotPasswordView.as_view(), name="auth-forgot-password"),
    path("auth/reset-password/", ResetPasswordView.as_view(), name="auth-reset-password"),
    path("reservations/public/", PublicReservationInput.as_view(), name="public-reservation"),
    path("reservations/", ReservationListCreateView.as_view(), name="reservations"),
    path("reservations/<int:pk>/", ReservationDetailView.as_view(), name="reservation-detail"),
    path("tables/", TableListView.as_view(), name="tables"),
    path("tables/<int:pk>/assign-guest/", TableAssignView.as_view(), name="table-assign"),
    path("tables/<int:pk>/release/", TableReleaseView.as_view(), name="table-release"),
    path("orders/", OrderListCreateView.as_view(), name="orders"),
    path("orders/<int:pk>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<int:pk>/add-items/", OrderAddItemsView.as_view(), name="order-add-items"),
    path("orders/<int:pk>/pay/", OrderPayView.as_view(), name="order-pay"),
    path("orders/<int:pk>/transfer-table/", OrderTransferTableView.as_view(), name="order-transfer-table"),
    path("orders/<int:pk>/comment/", OrderCommentView.as_view(), name="order-comment"),
    path("waiter/my-tables/", WaiterMyTablesView.as_view(), name="waiter-my-tables"),
    path("waiter/orders/<int:pk>/mark-served/", WaiterMarkServedView.as_view(), name="waiter-mark-served"),
    path("kitchen/queue/", KitchenQueueView.as_view(), name="kitchen-queue"),
    path("kitchen/orders/<int:pk>/start/", KitchenStartView.as_view(), name="kitchen-order-start"),
    path("kitchen/orders/<int:pk>/ready/", KitchenReadyView.as_view(), name="kitchen-order-ready"),
    path("analytics/shift-overview/", ShiftOverviewView.as_view(), name="shift-overview"),
    path("analytics/report/", AnalyticsReportView.as_view(), name="analytics-report"),
    path("", include(router.urls)),
]
