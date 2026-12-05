from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify


class Dish(models.Model):
	category = models.ForeignKey('categories.Category', on_delete=models.PROTECT, related_name='dishes')
	name = models.CharField(max_length=120)
	slug = models.SlugField(max_length=140, unique=True, blank=True)
	description = models.TextField()
	ingredients = models.TextField(blank=True)
	price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0)])
	image = models.ImageField(upload_to='dishes/', blank=True)
	preparation_minutes = models.PositiveSmallIntegerField(default=20)
	is_available = models.BooleanField(default=True)
	is_featured = models.BooleanField(default=False)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ('category__sort_order', 'name')
		indexes = [
			models.Index(fields=('is_available', 'is_featured')),
			models.Index(fields=('category', 'price')),
		]

	def save(self, *args, **kwargs):
		if not self.slug:
			self.slug = slugify(self.name)
		super().save(*args, **kwargs)

	def __str__(self):
		return self.name
