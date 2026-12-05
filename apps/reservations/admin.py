from django.contrib import admin

from .models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
	list_display = ('guest_name', 'user', 'reservation_date', 'reservation_time', 'party_size', 'status')
	list_filter = ('status', 'reservation_date', 'created_at')
	search_fields = ('guest_name', 'guest_phone', 'user__email')
	ordering = ('-reservation_date', '-reservation_time')
	autocomplete_fields = ('user',)
	readonly_fields = ('created_at', 'updated_at')
	fieldsets = (
		('Guest', {'fields': ('user', 'guest_name', 'guest_phone', 'party_size')}),
		('Reservation', {'fields': ('reservation_date', 'reservation_time', 'status', 'special_requests')}),
		('Timestamps', {'fields': ('created_at', 'updated_at')}),
	)
