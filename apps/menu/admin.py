from django.contrib import admin
from django.utils.html import format_html

from .models import Dish


@admin.register(Dish)
class DishAdmin(admin.ModelAdmin):
	list_display = ('name', 'category', 'price', 'is_available', 'is_featured', 'image_preview')
	list_filter = ('category', 'is_available', 'is_featured')
	search_fields = ('name', 'description', 'ingredients')
	prepopulated_fields = {'slug': ('name',)}
	ordering = ('category__sort_order', 'name')
	readonly_fields = ('image_preview', 'created_at', 'updated_at')
	fieldsets = (
		('Dish', {'fields': ('name', 'slug', 'category', 'description', 'ingredients')}),
		('Pricing and availability', {'fields': ('price', 'preparation_minutes', 'is_available', 'is_featured')}),
		('Image', {'fields': ('image', 'image_preview')}),
		('Timestamps', {'fields': ('created_at', 'updated_at')}),
	)

	@admin.display(description='Preview')
	def image_preview(self, obj):
		if obj.image:
			return format_html('<img src="{}" style="max-height:80px;max-width:120px" />', obj.image.url)
		return 'No image'
