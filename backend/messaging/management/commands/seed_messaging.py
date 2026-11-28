from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone

from marketplace.models import Area, Category, Product, Shop, ShopProduct, User
from messaging.models import Conversation, Message


class Command(BaseCommand):
    help = "Seed local sample conversations and messages for manual testing."

    def handle(self, *args, **kwargs):
        area, _ = Area.objects.get_or_create(name="Tongi", defaults={"district": "Gazipur"})

        customer, cust_created = User.objects.get_or_create(
            username="01700000001",
            defaults={
                "phone": "01700000001",
                "full_name": "Demo Customer",
                "role": User.Role.CUSTOMER,
            },
        )
        if cust_created:
            customer.set_password("DemoPass123!")
            customer.save()

        shopkeeper, shop_created = User.objects.get_or_create(
            username="01700000002",
            defaults={
                "phone": "01700000002",
                "full_name": "Demo Shopkeeper",
                "role": User.Role.SHOPKEEPER,
            },
        )
        if shop_created:
            shopkeeper.set_password("DemoPass123!")
            shopkeeper.save()

        admin_user, admin_created = User.objects.get_or_create(
            username="01700000009",
            defaults={
                "phone": "01700000009",
                "full_name": "Demo Admin",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if admin_created:
            admin_user.set_password("DemoPass123!")
            admin_user.save()

        shop, _ = Shop.objects.get_or_create(
            owner=shopkeeper,
            name="Tongi Fresh Mart",
            defaults={
                "area": area,
                "description": "Daily groceries from your neighborhood.",
                "phone": "01700000002",
                "address": "Tongi, Gazipur",
                "status": Shop.Status.APPROVED,
                "delivery_fee": Decimal("30.00"),
                "minimum_order": Decimal("100.00"),
            },
        )

        category, _ = Category.objects.get_or_create(
            name="Vegetables", defaults={"name_bn": "সবজি"}
        )
        product, _ = Product.objects.get_or_create(
            category=category,
            name="Potato",
            defaults={"name_bn": "আলু", "unit": "kg"},
        )
        shop_product, _ = ShopProduct.objects.get_or_create(
            shop=shop,
            product=product,
            defaults={"price": Decimal("35.00"), "stock": Decimal("50.000")},
        )

        conversation, conv_created = Conversation.objects.get_or_create(
            customer=customer,
            shop=shop,
            defaults={"product": shop_product},
        )
        if not conversation.messages.exists():
            m1 = Message.objects.create(
                conversation=conversation,
                sender=customer,
                text="আসসালামু আলাইকুম, আজকে তাজা আলু কি পাওয়া যাবে?",
                is_read=True,
            )
            m2 = Message.objects.create(
                conversation=conversation,
                sender=shopkeeper,
                text="ওয়ালাইকুম আসসালাম! জি, আমাদের দোকানে তাজা আলু স্টকে আছে।",
                is_read=False,
            )
            conversation.last_message_at = m2.created_at or timezone.now()
            conversation.save(update_fields=["last_message_at", "updated_at"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded messaging sample data (conversation={conversation.id}, created={conv_created})."
            )
        )
