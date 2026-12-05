from rest_framework import serializers

from apps.menu.models import Dish
from apps.menu.serializers import DishSerializer
from .models import Favorite


class FavoriteSerializer(serializers.ModelSerializer):
    dish = DishSerializer(read_only=True)
    dish_id = serializers.PrimaryKeyRelatedField(
        queryset=Dish.objects.filter(is_available=True), source='dish', write_only=True,
    )

    class Meta:
        model = Favorite
        fields = ('id', 'dish', 'dish_id', 'created_at')
        read_only_fields = ('id', 'created_at')

    def create(self, validated_data):
        user = self.context['request'].user
        favorite, created = Favorite.objects.get_or_create(user=user, **validated_data)
        if not created:
            raise serializers.ValidationError({'dish_id': 'This dish is already in your favorites.'})
        return favorite