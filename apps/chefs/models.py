from django.db import models


class Chef(models.Model):
	name = models.CharField(max_length=120)
	role = models.CharField(max_length=120)
	biography = models.TextField()
	image = models.ImageField(upload_to='chefs/', blank=True)
	sort_order = models.PositiveSmallIntegerField(default=0)
	is_active = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ('sort_order', 'name')
		indexes = [models.Index(fields=('is_active', 'sort_order'))]

	def __str__(self):
		return f'{self.name} - {self.role}'
