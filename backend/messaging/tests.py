from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from marketplace.models import Address, Area, Category, Order, Product, Shop, ShopProduct
from .models import Conversation, Message

User = get_user_model()


class MessagingApiTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username="01750000001", password="StrongPass123!", role="CUSTOMER", full_name="Rahim"
        )
        self.other_customer = User.objects.create_user(
            username="01750000002", password="StrongPass123!", role="CUSTOMER", full_name="Karim"
        )
        self.owner1 = User.objects.create_user(
            username="01750000003", password="StrongPass123!", role="SHOPKEEPER", full_name="Shop Owner 1"
        )
        self.owner2 = User.objects.create_user(
            username="01750000004", password="StrongPass123!", role="SHOPKEEPER", full_name="Shop Owner 2"
        )
        self.admin = User.objects.create_superuser(
            username="msg-admin", password="StrongPass123!", role="ADMIN", full_name="Platform Admin"
        )

        self.area = Area.objects.create(name="Uttara")
        self.shop1 = Shop.objects.create(
            owner=self.owner1,
            area=self.area,
            name="Uttara Grocery",
            phone="01750000003",
            address="Sector 7",
            status=Shop.Status.APPROVED,
        )
        self.shop2 = Shop.objects.create(
            owner=self.owner2,
            area=self.area,
            name="Mirpur Mart",
            phone="01750000004",
            address="Sector 10",
            status=Shop.Status.APPROVED,
        )
        self.pending_shop = Shop.objects.create(
            owner=self.owner2,
            area=self.area,
            name="Pending Shop",
            phone="01750000005",
            address="Sector 11",
            status=Shop.Status.PENDING,
        )

        self.category = Category.objects.create(name="Rice")
        self.product = Product.objects.create(category=self.category, name="Miniket", name_bn="মিনিকেট")
        self.shop_product1 = ShopProduct.objects.create(
            shop=self.shop1, product=self.product, price=Decimal("80.00"), stock=Decimal("20.000")
        )
        self.shop_product2 = ShopProduct.objects.create(
            shop=self.shop2, product=self.product, price=Decimal("82.00"), stock=Decimal("10.000")
        )

        self.address = Address.objects.create(
            user=self.customer, area=self.area, address_line="Road 12", phone="01750000001"
        )
        self.order1 = Order.objects.create(
            customer=self.customer,
            shop=self.shop1,
            address=self.address,
            subtotal=Decimal("160.00"),
            delivery_fee=Decimal("30.00"),
            total=Decimal("190.00"),
        )

    def test_unauthenticated_user_cannot_access_messaging(self):
        client = APIClient()
        self.assertEqual(client.get("/api/v1/messages/conversations/").status_code, 401)
        self.assertEqual(client.get("/api/v1/messages/unread-count/").status_code, 401)

    def test_get_or_create_conversation_per_customer_shop_pair(self):
        client = APIClient()
        client.force_authenticate(self.customer)

        res1 = client.post(
            "/api/v1/messages/conversations/",
            {"shop": self.shop1.id, "product": self.shop_product1.id},
            format="json",
        )
        self.assertEqual(res1.status_code, 201)
        conv_id = res1.data["id"]
        self.assertEqual(res1.data["product"], self.shop_product1.id)

        # Second call returns the same conversation (200) instead of creating a duplicate
        res2 = client.post(
            "/api/v1/messages/conversations/",
            {"shop": self.shop1.id, "order": str(self.order1.id)},
            format="json",
        )
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2.data["id"], conv_id)
        self.assertEqual(str(res2.data["order"]), str(self.order1.id))
        self.assertEqual(Conversation.objects.count(), 1)

    def test_cannot_start_conversation_with_own_shop_or_mismatched_product_or_pending_shop(self):
        client = APIClient()
        client.force_authenticate(self.owner1)
        own = client.post("/api/v1/messages/conversations/", {"shop": self.shop1.id}, format="json")
        self.assertEqual(own.status_code, 400)

        client.force_authenticate(self.customer)
        mismatched = client.post(
            "/api/v1/messages/conversations/",
            {"shop": self.shop1.id, "product": self.shop_product2.id},
            format="json",
        )
        self.assertEqual(mismatched.status_code, 400)

        pending = client.post(
            "/api/v1/messages/conversations/",
            {"shop": self.pending_shop.id},
            format="json",
        )
        self.assertEqual(pending.status_code, 400)

    def test_sender_forced_from_request_user_and_validation_enforced(self):
        client = APIClient()
        client.force_authenticate(self.customer)
        conv = Conversation.objects.create(customer=self.customer, shop=self.shop1)

        # Empty / whitespace rejected
        empty_res = client.post(
            f"/api/v1/messages/conversations/{conv.id}/messages/",
            {"text": "   \n\t  "},
            format="json",
        )
        self.assertEqual(empty_res.status_code, 400)

        # Too long rejected
        long_res = client.post(
            f"/api/v1/messages/conversations/{conv.id}/messages/",
            {"text": "a" * 2001},
            format="json",
        )
        self.assertEqual(long_res.status_code, 400)

        # Attempt to spoof sender is ignored; sender is always request.user
        ok_res = client.post(
            f"/api/v1/messages/conversations/{conv.id}/messages/",
            {"text": "  হ্যালো, চাল পাওয়া যাবে?  ", "sender": str(self.owner1.id)},
            format="json",
        )
        self.assertEqual(ok_res.status_code, 201)
        self.assertEqual(str(ok_res.data["sender"]), str(self.customer.id))
        self.assertEqual(ok_res.data["text"], "হ্যালো, চাল পাওয়া যাবে?")

    def test_isolation_prevents_other_customer_and_other_shopkeeper_access(self):
        conv = Conversation.objects.create(customer=self.customer, shop=self.shop1)
        Message.objects.create(conversation=conv, sender=self.customer, text="Secret message")

        # Another customer cannot read, send, mark-read, report, or see in list
        other_cust_client = APIClient()
        other_cust_client.force_authenticate(self.other_customer)
        self.assertEqual(len(other_cust_client.get("/api/v1/messages/conversations/").data["results"]), 0)
        self.assertEqual(other_cust_client.get(f"/api/v1/messages/conversations/{conv.id}/").status_code, 404)
        self.assertEqual(other_cust_client.get(f"/api/v1/messages/conversations/{conv.id}/messages/").status_code, 404)
        self.assertEqual(
            other_cust_client.post(
                f"/api/v1/messages/conversations/{conv.id}/messages/", {"text": "Hi"}, format="json"
            ).status_code,
            404,
        )
        self.assertEqual(other_cust_client.post(f"/api/v1/messages/conversations/{conv.id}/read/").status_code, 404)
        self.assertEqual(other_cust_client.post(f"/api/v1/messages/conversations/{conv.id}/report/").status_code, 404)

        # Another shopkeeper cannot access shop1's conversation
        other_owner_client = APIClient()
        other_owner_client.force_authenticate(self.owner2)
        self.assertEqual(len(other_owner_client.get("/api/v1/messages/conversations/").data["results"]), 0)
        self.assertEqual(other_owner_client.get(f"/api/v1/messages/conversations/{conv.id}/messages/").status_code, 404)
        self.assertEqual(
            other_owner_client.post(
                f"/api/v1/messages/conversations/{conv.id}/messages/", {"text": "Fake reply"}, format="json"
            ).status_code,
            404,
        )

    def test_unread_counts_and_mark_read(self):
        conv = Conversation.objects.create(customer=self.customer, shop=self.shop1)

        cust_client = APIClient()
        cust_client.force_authenticate(self.customer)
        shop_client = APIClient()
        shop_client.force_authenticate(self.owner1)

        # Customer sends 2 messages -> shopkeeper unread = 2, customer unread = 0
        cust_client.post(f"/api/v1/messages/conversations/{conv.id}/messages/", {"text": "Msg 1"}, format="json")
        cust_client.post(f"/api/v1/messages/conversations/{conv.id}/messages/", {"text": "Msg 2"}, format="json")

        self.assertEqual(cust_client.get("/api/v1/messages/unread-count/").data["unread_count"], 0)
        shop_unread = shop_client.get("/api/v1/messages/unread-count/").data
        self.assertEqual(shop_unread["unread_count"], 2)
        self.assertEqual(shop_unread["shopkeeper_unread"], 2)

        # Shopkeeper marks read -> shopkeeper unread = 0
        read_res = shop_client.post(f"/api/v1/messages/conversations/{conv.id}/read/")
        self.assertEqual(read_res.status_code, 200)
        self.assertEqual(read_res.data["updated"], 2)
        self.assertEqual(shop_client.get("/api/v1/messages/unread-count/").data["unread_count"], 0)

        # Shopkeeper replies -> customer unread = 1
        shop_client.post(f"/api/v1/messages/conversations/{conv.id}/messages/", {"text": "Reply 1"}, format="json")
        cust_unread = cust_client.get("/api/v1/messages/unread-count/").data
        self.assertEqual(cust_unread["unread_count"], 1)
        self.assertEqual(cust_unread["customer_unread"], 1)

    def test_admin_cannot_read_private_conversations_unless_reported(self):
        private_conv = Conversation.objects.create(customer=self.customer, shop=self.shop1)
        Message.objects.create(conversation=private_conv, sender=self.customer, text="Private chat")

        reported_conv = Conversation.objects.create(customer=self.other_customer, shop=self.shop2)
        Message.objects.create(conversation=reported_conv, sender=self.other_customer, text="Spam link")

        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)

        # Admin cannot access unreported conversations via participant or admin endpoints
        self.assertEqual(admin_client.get(f"/api/v1/messages/conversations/{private_conv.id}/").status_code, 404)
        self.assertEqual(admin_client.get(f"/api/v1/messages/conversations/{private_conv.id}/messages/").status_code, 404)
        self.assertEqual(admin_client.get(f"/api/v1/messages/admin/reported/{private_conv.id}/").status_code, 404)
        self.assertEqual(len(admin_client.get("/api/v1/messages/admin/reported/").data["results"]), 0)

        # Participant reports the conversation -> admin can see ONLY the reported conversation
        cust2_client = APIClient()
        cust2_client.force_authenticate(self.other_customer)
        rep_res = cust2_client.post(
            f"/api/v1/messages/conversations/{reported_conv.id}/report/",
            {"reason": "Suspicious external link"},
            format="json",
        )
        self.assertEqual(rep_res.status_code, 200)
        self.assertTrue(rep_res.data["is_reported"])

        admin_list = admin_client.get("/api/v1/messages/admin/reported/")
        self.assertEqual(admin_list.status_code, 200)
        self.assertEqual(len(admin_list.data["results"]), 1)
        self.assertEqual(admin_list.data["results"][0]["id"], str(reported_conv.id))

        admin_detail = admin_client.get(f"/api/v1/messages/admin/reported/{reported_conv.id}/")
        self.assertEqual(admin_detail.status_code, 200)
        self.assertEqual(len(admin_detail.data["messages"]), 1)
        self.assertEqual(admin_detail.data["messages"][0]["text"], "Spam link")

        # Non-admin users get 403 on admin reported endpoints
        cust2_admin_try = cust2_client.get("/api/v1/messages/admin/reported/")
        self.assertEqual(cust2_admin_try.status_code, 403)

    def test_shopkeeper_can_list_and_link_customer_order_for_their_shop_only(self):
        conv = Conversation.objects.create(customer=self.customer, shop=self.shop1)
        other_order = Order.objects.create(
            customer=self.other_customer,
            shop=self.shop2,
            address=self.address,
            subtotal=Decimal("100.00"),
            delivery_fee=Decimal("30.00"),
            total=Decimal("130.00"),
        )

        shop_client = APIClient()
        shop_client.force_authenticate(self.owner1)

        orders_res = shop_client.get(f"/api/v1/messages/conversations/{conv.id}/orders/")
        self.assertEqual(orders_res.status_code, 200)
        self.assertEqual(len(orders_res.data), 1)
        self.assertEqual(orders_res.data[0]["id"], str(self.order1.id))

        # Linking order from another shop/customer is rejected
        bad_patch = shop_client.patch(
            f"/api/v1/messages/conversations/{conv.id}/",
            {"order": str(other_order.id)},
            format="json",
        )
        self.assertEqual(bad_patch.status_code, 400)

        # Linking valid order succeeds
        good_patch = shop_client.patch(
            f"/api/v1/messages/conversations/{conv.id}/",
            {"order": str(self.order1.id)},
            format="json",
        )
        self.assertEqual(good_patch.status_code, 200)
        self.assertEqual(str(good_patch.data["order"]), str(self.order1.id))
        self.assertEqual(good_patch.data["order_info"]["order_number"], self.order1.order_number)
