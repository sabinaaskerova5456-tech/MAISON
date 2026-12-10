from django.contrib import admin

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


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "role", "is_on_shift", "shift_name"]
    list_filter = ["role", "is_on_shift"]
    search_fields = ["user__email", "user__first_name", "user__last_name"]


@admin.register(Dish)
class DishAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "price", "kitchen_station", "is_available", "is_featured"]
    list_filter = ["category", "kitchen_station", "is_available", "is_featured"]
    search_fields = ["title", "slug"]
    prepopulated_fields = {"slug": ["title"]}


admin.site.register(Category)
admin.site.register(RestaurantTable)
admin.site.register(Reservation)
admin.site.register(ReservationHistory)
admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(OrderHistory)
