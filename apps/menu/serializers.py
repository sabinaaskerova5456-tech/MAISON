from rest_framework import serializers

from apps.categories.serializers import CategorySerializer
from .models import Dish


class DishSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)

    class Meta:
        model = Dish
        fields = (
            'id', 'name', 'slug', 'category', 'description', 'ingredients', 'price',
            'image', 'preparation_minutes', 'is_available', 'is_featured',
        )