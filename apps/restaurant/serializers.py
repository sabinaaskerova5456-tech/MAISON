from rest_framework import serializers

from .models import Banner, RestaurantInfo


class RestaurantInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = RestaurantInfo
        fields = (
            'name', 'description', 'address', 'phone', 'email', 'opening_time',
            'closing_time', 'reservation_duration_minutes', 'max_party_size', 'updated_at',
        )


class BannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Banner
        fields = ('id', 'title', 'subtitle', 'image', 'link_url')