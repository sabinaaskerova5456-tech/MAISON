from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Favorite
from .serializers import FavoriteSerializer


class FavoriteListCreateView(generics.ListCreateAPIView):
	queryset = Favorite.objects.none()
	serializer_class = FavoriteSerializer
	permission_classes = (permissions.IsAuthenticated,)

	def get_queryset(self):
		if getattr(self, 'swagger_fake_view', False):
			return Favorite.objects.none()
		return Favorite.objects.filter(user=self.request.user).select_related('dish', 'dish__category')


class FavoriteDeleteView(APIView):
	permission_classes = (permissions.IsAuthenticated,)

	@extend_schema(
		parameters=[OpenApiParameter('dish_id', int, OpenApiParameter.PATH)],
		request=None,
		responses={204: None},
	)
	def delete(self, request, dish_id):
		favorite = get_object_or_404(Favorite, user=request.user, dish_id=dish_id)
		favorite.delete()
		return Response(status=status.HTTP_204_NO_CONTENT)
