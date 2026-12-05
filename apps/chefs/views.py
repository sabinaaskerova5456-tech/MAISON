from rest_framework import generics

from .models import Chef
from .serializers import ChefSerializer


class ChefListView(generics.ListAPIView):
	queryset = Chef.objects.filter(is_active=True)
	serializer_class = ChefSerializer


class ChefDetailView(generics.RetrieveAPIView):
	queryset = Chef.objects.filter(is_active=True)
	serializer_class = ChefSerializer
