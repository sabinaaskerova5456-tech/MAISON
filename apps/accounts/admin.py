from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import User


class EmailUserCreationForm(UserCreationForm):
	class Meta(UserCreationForm.Meta):
		model = User
		fields = ('email',)


class EmailUserChangeForm(UserChangeForm):
	class Meta:
		model = User
		fields = '__all__'


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
	form = EmailUserChangeForm
	add_form = EmailUserCreationForm
	ordering = ('email',)
	list_display = ('email', 'first_name', 'last_name', 'phone', 'is_staff', 'is_active')
	list_filter = ('is_staff', 'is_active', 'is_superuser')
	search_fields = ('email', 'first_name', 'last_name', 'phone')
	fieldsets = (
		(None, {'fields': ('email', 'password')}),
		('Personal info', {'fields': ('first_name', 'last_name', 'phone')}),
		('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
		('Important dates', {'fields': ('last_login', 'date_joined')}),
	)
	add_fieldsets = ((None, {'classes': ('wide',), 'fields': ('email', 'password1', 'password2')}),)
