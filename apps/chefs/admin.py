from django.contrib import admin
from django.utils.html import format_html

from .models import Chef


@admin.register(Chef)
class ChefAdmin(admin.ModelAdmin):
	list_display = ('name', 'role', 'sort_order', 'is_active', 'image_preview')
	list_filter = ('is_active',)
	search_fields = ('name', 'role', 'biography')
	ordering = ('sort_order', 'name')
	readonly_fields = ('image_preview', 'created_at', 'updated_at')

	@admin.display(description='Preview')
	def image_preview(self, obj):
		if obj.image:
			return format_html('<img src="{}" style="max-height:80px;max-width:120px" />', obj.image.url)
		return 'No image'
