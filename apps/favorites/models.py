from django.conf import settings
from django.db import models


class Favorite(models.Model):
	user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favorites')
	dish = models.ForeignKey('menu.Dish', on_delete=models.CASCADE, related_name='favorited_by')
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		ordering = ('-created_at',)
		constraints = [models.UniqueConstraint(fields=('user', 'dish'), name='unique_user_favorite_dish')]
		indexes = [models.Index(fields=('user', 'created_at'))]

	def __str__(self):
		return f'{self.user} - {self.dish}'
