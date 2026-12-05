from datetime import time

from django.core.management.base import BaseCommand

from apps.categories.models import Category
from apps.chefs.models import Chef
from apps.gallery.models import Gallery
from apps.menu.models import Dish
from apps.restaurant.models import Banner, RestaurantInfo


class Command(BaseCommand):
    help = 'Create or update realistic MAISON Restaurant sample content.'

    def handle(self, *args, **options):
        categories = (
            ('starters', 'Starters', 'Seasonal plates to begin the meal.', 1),
            ('mains', 'Main Courses', 'Contemporary French classics from the kitchen.', 2),
            ('seafood', 'From the Sea', 'Fresh fish and shellfish, simply prepared.', 3),
            ('desserts', 'Desserts', 'House-made pastries and elegant finishes.', 4),
            ('beverages', 'Beverages', 'Carefully selected drinks and house favourites.', 5),
        )
        category_objects = {}
        for slug, name, description, order in categories:
            category_objects[slug], _ = Category.objects.update_or_create(
                slug=slug,
                defaults={'name': name, 'description': description, 'sort_order': order, 'is_active': True},
            )

        dishes = (
            ('burrata-tomatoes', 'Burrata & Heirloom Tomatoes', 'starters', 'Creamy burrata, ripe tomatoes, basil oil and toasted sourdough.', 'Burrata, heirloom tomatoes, basil, sourdough', '16.00', 12, True),
            ('beef-tartare', 'Hand-Cut Beef Tartare', 'starters', 'Prime beef, capers, shallot, mustard and golden pommes gaufrettes.', 'Beef tenderloin, capers, shallot, Dijon mustard, egg yolk', '19.00', 15, True),
            ('onion-soup', 'French Onion Soup', 'starters', 'Slow-caramelised onions, rich beef broth and Gruyere gratinee.', 'Onion, beef stock, thyme, Gruyere, country bread', '14.00', 25, False),
            ('roast-chicken', 'Sunday Roast Chicken', 'mains', 'Herb-roasted free-range chicken with silky jus and seasonal vegetables.', 'Free-range chicken, thyme, root vegetables, chicken jus', '29.00', 35, True),
            ('beef-bourguignon', 'Boeuf Bourguignon', 'mains', 'Red-wine braised beef, pearl onions, mushrooms and buttered potato.', 'Beef cheek, Burgundy wine, pearl onion, mushrooms, potato', '32.00', 40, True),
            ('wild-mushroom-risotto', 'Wild Mushroom Risotto', 'mains', 'Carnaroli rice, wild mushrooms, aged Parmesan and fresh herbs.', 'Carnaroli rice, porcini, Parmesan, shallot, herbs', '26.00', 28, False),
            ('seared-scallops', 'Seared Scallops', 'seafood', 'Golden scallops, cauliflower veloute, brown butter and crisp capers.', 'Scallops, cauliflower, brown butter, capers, lemon', '34.00', 22, True),
            ('roasted-sea-bass', 'Roasted Sea Bass', 'seafood', 'Market-fresh sea bass with fennel, citrus and a delicate shellfish sauce.', 'Sea bass, fennel, orange, shellfish stock, parsley', '36.00', 30, False),
            ('moules-frites', 'Moules Mariniere', 'seafood', 'Mussels steamed with white wine, shallots and parsley, served with fries.', 'Mussels, white wine, shallot, parsley, French fries', '27.00', 24, False),
            ('creme-brulee', 'Vanilla Creme Brulee', 'desserts', 'Madagascar vanilla custard under a thin caramelised sugar crust.', 'Cream, egg yolk, vanilla, cane sugar', '12.00', 10, True),
            ('chocolate-tart', 'Dark Chocolate Tart', 'desserts', 'Valrhona chocolate ganache, cocoa pastry and creme fraiche.', 'Dark chocolate, butter, flour, cream, creme fraiche', '13.00', 15, True),
            ('tarte-tatin', 'Apple Tarte Tatin', 'desserts', 'Caramelised apples and crisp pastry with house-made vanilla ice cream.', 'Apples, puff pastry, butter, sugar, vanilla ice cream', '12.00', 18, False),
            ('house-lemonade', 'Maison Lemonade', 'beverages', 'Fresh lemon, sparkling water and a hint of rosemary.', 'Lemon, sparkling water, rosemary, cane sugar', '7.00', 5, False),
            ('espresso-martini', 'Espresso Martini', 'beverages', 'A balanced after-dinner classic with fresh espresso and vanilla.', 'Vodka, espresso, coffee liqueur, vanilla', '15.00', 5, False),
            ('french-75', 'French 75', 'beverages', 'Gin, lemon and Champagne for a bright, elegant aperitif.', 'Gin, Champagne, lemon, sugar', '17.00', 5, False),
        )
        for slug, name, category, description, ingredients, price, minutes, featured in dishes:
            Dish.objects.update_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'category': category_objects[category],
                    'description': description,
                    'ingredients': ingredients,
                    'price': price,
                    'preparation_minutes': minutes,
                    'is_available': True,
                    'is_featured': featured,
                },
            )

        Chef.objects.update_or_create(
            name='Claire Moreau',
            defaults={
                'role': 'Executive Chef',
                'biography': 'Claire brings a thoughtful, seasonal approach to French cooking, shaped by years in Lyon and Paris kitchens.',
                'sort_order': 1,
                'is_active': True,
            },
        )
        Chef.objects.update_or_create(
            name='Julien Laurent',
            defaults={
                'role': 'Head Pastry Chef',
                'biography': 'Julien creates restrained, ingredient-led desserts inspired by classic patisserie and the changing seasons.',
                'sort_order': 2,
                'is_active': True,
            },
        )

        RestaurantInfo.objects.update_or_create(
            pk=1,
            defaults={
                'name': 'MAISON Restaurant',
                'description': 'A neighbourhood table for thoughtful French cooking, seasonal ingredients and unhurried evenings.',
                'address': '18 Rue des Fleurs, Paris',
                'phone': '+33 1 42 00 18 18',
                'email': 'bonjour@maison.example',
                'opening_time': time(12, 0),
                'closing_time': time(22, 30),
                'reservation_duration_minutes': 120,
                'max_party_size': 12,
            },
        )
        for order, title, subtitle in (
            (1, 'A table at MAISON', 'Seasonal French cooking, served with care.'),
            (2, 'The evening menu', 'A few good things, made slowly and shared.'),
        ):
            Banner.objects.update_or_create(
                title=title,
                defaults={'subtitle': subtitle, 'sort_order': order, 'is_active': True},
            )

        for order, title, alt_text in (
            (1, 'The dining room', 'The MAISON dining room'),
            (2, 'At the pass', 'A dish being finished at the kitchen pass'),
            (3, 'A table set for dinner', 'A table set for an evening at MAISON'),
        ):
            Gallery.objects.update_or_create(
                title=title,
                defaults={'alt_text': alt_text, 'sort_order': order, 'is_active': True},
            )

        self.stdout.write(self.style.SUCCESS('MAISON sample content is ready. Add original images in Django Admin.'))