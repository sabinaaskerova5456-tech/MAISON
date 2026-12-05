from django.contrib import admin
from django.utils.html import format_html

from .models import Banner, RestaurantInfo


@admin.register(RestaurantInfo)
class RestaurantInfoAdmin(admin.ModelAdmin):
	list_display = ('name', 'phone', 'email', 'opening_time', 'closing_time', 'updated_at')
	search_fields = ('name', 'address', 'email', 'phone')
	fieldsets = (
		('Restaurant', {'fields': ('name', 'description')}),
		('Contact', {'fields': ('address', 'phone', 'email')}),
		('Opening hours and reservations', {'fields': ('opening_time', 'closing_time', 'reservation_duration_minutes', 'max_party_size')}),
	)

	def has_delete_permission(self, request, obj=None):
		return False


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
	list_display = ('title', 'sort_order', 'is_active', 'starts_at', 'ends_at', 'image_preview')
	list_filter = ('is_active',)
	search_fields = ('title', 'subtitle')
	ordering = ('sort_order', '-created_at')
	readonly_fields = ('image_preview', 'created_at', 'updated_at')

	@admin.display(description='Preview')
	def image_preview(self, obj):
		if obj.image:
			return format_html('<img src="{}" style="max-height:80px;max-width:120px" />', obj.image.url)
		return 'No image'
