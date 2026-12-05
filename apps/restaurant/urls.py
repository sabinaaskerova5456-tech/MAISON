from django.urls import path

from .views import BannerListView, RestaurantInfoView

urlpatterns = [
    path('info/', RestaurantInfoView.as_view(), name='restaurant-info'),
    path('banners/', BannerListView.as_view(), name='banner-list'),
]