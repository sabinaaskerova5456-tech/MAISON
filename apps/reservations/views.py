from rest_framework import permissions, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from drf_spectacular.utils import extend_schema

from .models import Reservation
from .serializers import ReservationSerializer


class ReservationViewSet(ModelViewSet):
	serializer_class = ReservationSerializer
	permission_classes = (permissions.IsAuthenticated,)
	http_method_names = ('get', 'post', 'head', 'options')

	def get_queryset(self):
		if getattr(self, 'swagger_fake_view', False):
			return Reservation.objects.none()
		return Reservation.objects.filter(user=self.request.user)

	@extend_schema(request=None, responses={200: ReservationSerializer})
	@action(detail=True, methods=('post',))
	def cancel(self, request, pk=None):
		reservation = self.get_object()
		if reservation.status in (Reservation.Status.CANCELLED, Reservation.Status.COMPLETED):
			raise ValidationError({'status': 'This reservation cannot be cancelled.'})
		reservation.status = Reservation.Status.CANCELLED
		reservation.save(update_fields=('status', 'updated_at'))
		return Response(self.get_serializer(reservation).data, status=status.HTTP_200_OK)
