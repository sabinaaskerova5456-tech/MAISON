from django.contrib import admin
from django.utils.html import format_html

from .models import Gallery


@admin.register(Gallery)
class GalleryAdmin(admin.ModelAdmin):
	list_display = ('title', 'alt_text', 'sort_order', 'is_active', 'image_preview')
	list_filter = ('is_active',)
	search_fields = ('title', 'alt_text')
	ordering = ('sort_order', '-created_at')
	readonly_fields = ('image_preview', 'created_at', 'updated_at')

	@admin.display(description='Preview')
	def image_preview(self, obj):
		if obj.image:
			return format_html('<img src="{}" style="max-height:80px;max-width:120px" />', obj.image.url)
		return 'No image'
