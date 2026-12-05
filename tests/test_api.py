import json
from datetime import date, time, timedelta

from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.categories.models import Category
from apps.chefs.models import Chef
from apps.favorites.models import Favorite
from apps.gallery.models import Gallery
from apps.menu.models import Dish
from apps.reservations.models import Reservation
from apps.restaurant.models import Banner, RestaurantInfo


class MaisonAPITestCase(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='guest@example.com', password='MaisonStrong!2026', first_name='Alex',
        )
        self.other_user = User.objects.create_user(
            email='other@example.com', password='MaisonStrong!2026',
        )
        self.category = Category.objects.create(name='Mains', slug='mains', description='Main courses')
        self.dish = Dish.objects.create(
            name='Beef Tartare', slug='beef-tartare', category=self.category,
            description='Hand-cut beef with capers.', ingredients='Beef, capers',
            price='19.00', is_featured=True,
        )
        self.unavailable_dish = Dish.objects.create(
            name='Unavailable Dish', slug='unavailable-dish', category=self.category,
            description='Not available.', price='12.00', is_available=False,
        )
        RestaurantInfo.objects.create(
            description='Seasonal French cooking.', address='18 Rue des Fleurs',
            phone='+33142001818', email='bonjour@example.com',
            opening_time=time(12), closing_time=time(22, 30),
        )

    def authenticate(self, user=None):
        self.client.force_authenticate(user=user or self.user)


class AuthenticationTests(MaisonAPITestCase):
    def test_registration_validates_password_and_creates_email_user(self):
        response = self.client.post('/api/v1/auth/register/', {
            'email': 'new@example.com', 'password': 'MaisonStrong!2026', 'first_name': 'New',
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(email='new@example.com').exists())
        self.assertNotIn('password', response.data)

        weak_response = self.client.post('/api/v1/auth/register/', {
            'email': 'weak@example.com', 'password': '123',
        })
        self.assertEqual(weak_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_jwt_login_refresh_and_profile_update(self):
        login = self.client.post('/api/v1/auth/token/', {
            'email': 'guest@example.com', 'password': 'MaisonStrong!2026',
        })
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        refreshed = self.client.post('/api/v1/auth/token/refresh/', {'refresh': login.data['refresh']})
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        profile = self.client.patch('/api/v1/auth/profile/', {'phone': '+33123456789'})
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data['phone'], '+33123456789')

    def test_profile_requires_authentication(self):
        response = self.client.get('/api/v1/auth/profile/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class AdminTests(MaisonAPITestCase):
    def test_email_user_creation_form_is_available_to_admin(self):
        admin_user = User.objects.create_superuser('admin@example.com', 'AdminStrong!2026')
        self.client.force_login(admin_user)
        response = self.client.get(reverse('admin:accounts_user_add'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class CatalogTests(MaisonAPITestCase):
    def test_root_and_api_index_show_documentation_links(self):
        for path in ('/', '/api/', '/api/v1/'):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                payload = json.loads(response.content)
                self.assertEqual(payload['api'], '/api/v1/')
                self.assertIn('menu', payload['endpoints'])
                self.assertEqual(payload['documentation'], '/api/docs/')

    def test_categories_menu_search_filters_featured_and_availability(self):
        self.assertEqual(self.client.get('/api/v1/categories/').status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get('/api/v1/categories/mains/').status_code, status.HTTP_200_OK)

        listing = self.client.get('/api/v1/menu/?search=tartare&min_price=18&max_price=20')
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data['count'], 1)
        self.assertEqual(listing.data['results'][0]['slug'], self.dish.slug)

        featured = self.client.get('/api/v1/menu/featured/')
        self.assertEqual(featured.data['count'], 1)
        unavailable = self.client.get('/api/v1/menu/unavailable-dish/')
        self.assertEqual(unavailable.status_code, status.HTTP_404_NOT_FOUND)

    def test_openapi_and_swagger_are_available(self):
        schema = self.client.get('/api/schema/')
        docs = self.client.get('/api/docs/')
        self.assertEqual(schema.status_code, status.HTTP_200_OK)
        self.assertEqual(docs.status_code, status.HTTP_200_OK)


class FavoriteTests(MaisonAPITestCase):
    def test_favorite_create_duplicate_remove_and_owner_scope(self):
        self.authenticate()
        url = '/api/v1/favorites/'
        created = self.client.post(url, {'dish_id': self.dish.pk})
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(self.client.get(url).data['count'], 1)

        duplicate = self.client.post(url, {'dish_id': self.dish.pk})
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        unavailable = self.client.post(url, {'dish_id': self.unavailable_dish.pk})
        self.assertEqual(unavailable.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(self.client.get(url).data['count'], 0)
        self.assertEqual(self.client.delete(f'{url}{self.dish.pk}/').status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.client.delete(f'{url}{self.dish.pk}/').status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Favorite.objects.exists())


class ReservationTests(MaisonAPITestCase):
    def reservation_payload(self, **overrides):
        payload = {
            'reservation_date': (date.today() + timedelta(days=2)).isoformat(),
            'reservation_time': '19:00',
            'party_size': 4,
            'guest_name': 'Alex Guest',
            'guest_phone': '+33123456789',
            'special_requests': 'Window table, if available.',
        }
        payload.update(overrides)
        return payload

    def test_create_list_detail_cancel_and_owner_permissions(self):
        self.authenticate()
        base_url = '/api/v1/reservations/'
        created = self.client.post(base_url, self.reservation_payload())
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        reservation_id = created.data['id']
        self.assertEqual(self.client.get(base_url).data['count'], 1)
        self.assertEqual(self.client.get(f'{base_url}{reservation_id}/').status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(self.client.get(f'{base_url}{reservation_id}/').status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.user)
        cancelled = self.client.post(f'{base_url}{reservation_id}/cancel/')
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled.data['status'], Reservation.Status.CANCELLED)

    def test_invalid_date_opening_time_and_party_size_are_rejected(self):
        self.authenticate()
        base_url = '/api/v1/reservations/'
        cases = (
            self.reservation_payload(reservation_date=(date.today() - timedelta(days=1)).isoformat()),
            self.reservation_payload(reservation_time='10:00'),
            self.reservation_payload(party_size=13),
        )
        for payload in cases:
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post(base_url, payload).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Reservation.objects.count(), 0)


class SampleDataTests(MaisonAPITestCase):
    def test_seed_command_is_repeatable_and_uses_no_fake_media(self):
        call_command('seed_maison', verbosity=0)
        counts = (Category.objects.count(), Dish.objects.count())
        self.assertGreaterEqual(counts[0], 5)
        self.assertGreaterEqual(counts[1], 12)
        self.assertGreaterEqual(RestaurantInfo.objects.count(), 1)
        self.assertGreaterEqual(Chef.objects.count(), 2)
        self.assertGreaterEqual(Banner.objects.count(), 2)
        self.assertGreaterEqual(Gallery.objects.count(), 3)

        call_command('seed_maison', verbosity=0)
        self.assertEqual((Category.objects.count(), Dish.objects.count()), counts)
        self.assertFalse(Dish.objects.filter(image__isnull=False).exclude(image='').exists())