from rest_framework import generics

from .models import Gallery
from .serializers import GallerySerializer


class GalleryListView(generics.ListAPIView):
	queryset = Gallery.objects.filter(is_active=True)
	serializer_class = GallerySerializer
