from django.shortcuts import render
from rest_framework import generics
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter, SearchFilter

from .filters import DishFilter
from .models import Dish
from .serializers import DishSerializer


class DishListView(generics.ListAPIView):
	serializer_class = DishSerializer
	filter_backends = (DjangoFilterBackend, SearchFilter, OrderingFilter)
	filterset_class = DishFilter
	search_fields = ('name', 'description', 'ingredients', 'category__name')
	ordering_fields = ('name', 'price', 'created_at')
	ordering = ('category__sort_order', 'name')

	def get_queryset(self):
		return Dish.objects.filter(is_available=True, category__is_active=True).select_related('category')


class DishDetailView(generics.RetrieveAPIView):
	serializer_class = DishSerializer
	lookup_field = 'slug'

	def get_queryset(self):
		return Dish.objects.filter(is_available=True, category__is_active=True).select_related('category')


class FeaturedDishListView(DishListView):
	def get_queryset(self):
		return super().get_queryset().filter(is_featured=True)
