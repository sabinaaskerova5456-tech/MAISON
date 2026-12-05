from datetime import datetime

from django.utils import timezone
from rest_framework import serializers

from apps.restaurant.models import RestaurantInfo
from .models import Reservation


class ReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reservation
        fields = (
            'id', 'reservation_date', 'reservation_time', 'party_size', 'guest_name',
            'guest_phone', 'special_requests', 'status', 'created_at',
        )
        read_only_fields = ('id', 'status', 'created_at')

    def validate(self, attrs):
        reservation_date = attrs.get('reservation_date')
        reservation_time = attrs.get('reservation_time')
        party_size = attrs.get('party_size')
        if self.instance:
            raise serializers.ValidationError('Reservations can only be updated by cancelling them.')
        today = timezone.localdate()
        if reservation_date < today:
            raise serializers.ValidationError({'reservation_date': 'Reservation date must be today or later.'})
        if reservation_date == today:
            local_now = timezone.localtime()
            requested = datetime.combine(reservation_date, reservation_time)
            if requested <= local_now.replace(tzinfo=None):
                raise serializers.ValidationError({'reservation_time': 'Choose a future reservation time.'})
        info = RestaurantInfo.objects.first()
        if info and not info.opening_time <= reservation_time < info.closing_time:
            raise serializers.ValidationError({'reservation_time': 'Requested time is outside opening hours.'})
        if info and party_size > info.max_party_size:
            raise serializers.ValidationError({'party_size': f'Maximum party size is {info.max_party_size}.'})
        return attrs

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)