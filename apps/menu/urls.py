from django.urls import path

from .views import DishDetailView, DishListView, FeaturedDishListView

urlpatterns = [
    path('', DishListView.as_view(), name='dish-list'),
    path('featured/', FeaturedDishListView.as_view(), name='featured-dishes'),
    path('<slug:slug>/', DishDetailView.as_view(), name='dish-detail'),
]