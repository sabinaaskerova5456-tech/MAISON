from django.db import models


class Gallery(models.Model):
	title = models.CharField(max_length=120)
	image = models.ImageField(upload_to='gallery/', blank=True)
	alt_text = models.CharField(max_length=180)
	sort_order = models.PositiveSmallIntegerField(default=0)
	is_active = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ('sort_order', '-created_at')
		indexes = [models.Index(fields=('is_active', 'sort_order'))]

	def __str__(self):
		return self.title
