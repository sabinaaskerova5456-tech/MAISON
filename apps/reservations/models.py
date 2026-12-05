from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Reservation(models.Model):
	class Status(models.TextChoices):
		PENDING = 'pending', 'Pending'
		CONFIRMED = 'confirmed', 'Confirmed'
		CANCELLED = 'cancelled', 'Cancelled'
		COMPLETED = 'completed', 'Completed'

	user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reservations')
	reservation_date = models.DateField()
	reservation_time = models.TimeField()
	party_size = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
	guest_name = models.CharField(max_length=120)
	guest_phone = models.CharField(max_length=20)
	special_requests = models.TextField(blank=True, max_length=1000)
	status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ('-reservation_date', '-reservation_time')
		indexes = [models.Index(fields=('user', 'reservation_date')), models.Index(fields=('status', 'reservation_date'))]

	def __str__(self):
		return f'{self.guest_name} - {self.reservation_date} {self.reservation_time}'
