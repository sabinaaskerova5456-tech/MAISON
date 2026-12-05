from django.contrib import admin

from .models import Favorite


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
	list_display = ('user', 'dish', 'created_at')
	list_filter = ('created_at',)
	search_fields = ('user__email', 'dish__name')
	autocomplete_fields = ('user', 'dish')
	readonly_fields = ('created_at',)
