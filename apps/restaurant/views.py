from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Banner, RestaurantInfo
from .serializers import BannerSerializer, RestaurantInfoSerializer


class RestaurantInfoView(APIView):
	@extend_schema(responses=RestaurantInfoSerializer)
	def get(self, request):
		info = RestaurantInfo.objects.first()
		if not info:
			raise NotFound('Restaurant information has not been configured.')
		return Response(RestaurantInfoSerializer(info).data)


class BannerListView(generics.ListAPIView):
	serializer_class = BannerSerializer

	def get_queryset(self):
		now = timezone.now()
		return Banner.objects.filter(is_active=True).filter(
			(Q(starts_at__isnull=True) | Q(starts_at__lte=now))
			& (Q(ends_at__isnull=True) | Q(ends_at__gte=now))
		)
