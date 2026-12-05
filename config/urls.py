"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def api_root(request):
    return JsonResponse({
        'name': 'MAISON Restaurant API',
        'version': 'v1',
        'api': '/api/v1/',
        'endpoints': {
            'auth': '/api/v1/auth/',
            'categories': '/api/v1/categories/',
            'menu': '/api/v1/menu/',
            'favorites': '/api/v1/favorites/',
            'reservations': '/api/v1/reservations/',
            'chefs': '/api/v1/chefs/',
            'gallery': '/api/v1/gallery/',
            'restaurant': '/api/v1/restaurant/',
        },
        'documentation': '/api/docs/',
        'openapi_schema': '/api/schema/',
    })


urlpatterns = [
    path('', api_root, name='api-root'),
    path('api/', api_root, name='api-index'),
    path('api/v1/', api_root, name='api-v1-root'),
    path('admin/', admin.site.urls),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/categories/', include('apps.categories.urls')),
    path('api/v1/menu/', include('apps.menu.urls')),
    path('api/v1/favorites/', include('apps.favorites.urls')),
    path('api/v1/reservations/', include('apps.reservations.urls')),
    path('api/v1/chefs/', include('apps.chefs.urls')),
    path('api/v1/gallery/', include('apps.gallery.urls')),
    path('api/v1/restaurant/', include('apps.restaurant.urls')),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
