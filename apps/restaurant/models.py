from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class RestaurantInfo(models.Model):
	name = models.CharField(max_length=120, default='MAISON Restaurant')
	description = models.TextField()
	address = models.CharField(max_length=240)
	phone = models.CharField(max_length=30)
	email = models.EmailField()
	opening_time = models.TimeField()
	closing_time = models.TimeField()
	reservation_duration_minutes = models.PositiveSmallIntegerField(default=120)
	max_party_size = models.PositiveSmallIntegerField(default=12, validators=[MinValueValidator(1), MaxValueValidator(12)])
	updated_at = models.DateTimeField(auto_now=True)

	def save(self, *args, **kwargs):
		self.pk = 1
		super().save(*args, **kwargs)

	def delete(self, *args, **kwargs):
		raise ValueError('Restaurant information cannot be deleted.')

	def __str__(self):
		return self.name


class Banner(models.Model):
	title = models.CharField(max_length=120)
	subtitle = models.CharField(max_length=240, blank=True)
	image = models.ImageField(upload_to='banners/', blank=True)
	link_url = models.URLField(blank=True)
	sort_order = models.PositiveSmallIntegerField(default=0)
	is_active = models.BooleanField(default=True)
	starts_at = models.DateTimeField(null=True, blank=True)
	ends_at = models.DateTimeField(null=True, blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ('sort_order', '-created_at')
		indexes = [models.Index(fields=('is_active', 'sort_order'))]

	def __str__(self):
		return self.title
