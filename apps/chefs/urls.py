from django.urls import path

from .views import ChefDetailView, ChefListView

urlpatterns = [
    path('', ChefListView.as_view(), name='chef-list'),
    path('<int:pk>/', ChefDetailView.as_view(), name='chef-detail'),
]