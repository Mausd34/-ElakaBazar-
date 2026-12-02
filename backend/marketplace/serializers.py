import re
from decimal import Decimal
from django.db.models import Q
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import User, Area, Address, Shop, Category, Product, ShopProduct, Cart, CartItem, Order, OrderItem, OrderStatusHistory, Shipment, Review

BD_PHONE_REGEX = re.compile(r"^01[3-9]\d{8}$")


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    class Meta:
        model = User
        fields = ["id", "username", "phone", "full_name", "password"]

    def validate_username(self, value):
        return value.strip()

    def validate_phone(self, value):
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not BD_PHONE_REGEX.match(cleaned):
            raise serializers.ValidationError("একটি বৈধ বাংলাদেশি মোবাইল নম্বর দিন (উদ: 017XXXXXXXX)।")
        if User.objects.filter(phone=cleaned).exists():
            raise serializers.ValidationError("এই মোবাইল নম্বরটি দিয়ে আগেই অ্যাকাউন্ট তৈরি করা হয়েছে।")
        return cleaned

    def create(self, validated):
        password = validated.pop("password")
        user = User(**validated, role=User.Role.CUSTOMER)
        user.set_password(password)
        user.save()
        return user


class PhoneOrUsernameTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        identifier = str(attrs.get(self.username_field, "")).strip()
        if not identifier:
            raise AuthenticationFailed("ফোন নম্বর অথবা ইউজারনেম দিন।")
        user = User.objects.filter(Q(username=identifier) | Q(phone=identifier)).first()
        if user is not None:
            attrs[self.username_field] = user.username
        else:
            attrs[self.username_field] = identifier
        try:
            return super().validate(attrs)
        except AuthenticationFailed:
            raise AuthenticationFailed("ফোন নম্বর/ইউজারনেম অথবা পাসওয়ার্ড সঠিক নয়।")


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "phone", "full_name", "role", "is_staff", "is_superuser"]

class AreaSerializer(serializers.ModelSerializer):
    class Meta: model = Area; fields = ["id", "name", "district"]

class AddressSerializer(serializers.ModelSerializer):
    area_name = serializers.CharField(source="area.name", read_only=True)
    class Meta:
        model = Address
        fields = ["id", "area", "area_name", "address_line", "landmark", "phone", "is_default", "latitude", "longitude"]
        read_only_fields = ["id"]
    def create(self, validated):
        return Address.objects.create(user=self.context["request"].user, **validated)

class ShopSerializer(serializers.ModelSerializer):
    area_name = serializers.CharField(source="area.name", read_only=True)
    class Meta:
        model = Shop
        fields = ["id", "name", "description", "phone", "address", "area", "area_name", "is_open", "status", "delivery_fee", "minimum_order"]
        read_only_fields = ["status"]

class CatalogProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    class Meta:
        model = Product
        fields = ["id", "name", "name_bn", "unit", "category", "category_name", "image_url"]
        read_only_fields = fields

class CategorySerializer(serializers.ModelSerializer):
    class Meta: model = Category; fields = ["id", "name", "name_bn", "image_url"]

class ProductCatalogSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    class Meta:
        model = Product
        fields = ["id", "name", "name_bn", "unit", "category", "category_name", "image_url"]

class ShopProductSerializer(serializers.ModelSerializer):
    shop = serializers.PrimaryKeyRelatedField(queryset=Shop.objects.all())
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_name_bn = serializers.CharField(source="product.name_bn", read_only=True)
    unit = serializers.CharField(source="product.unit", read_only=True)
    image_url = serializers.CharField(source="product.image_url", read_only=True)
    category_name = serializers.CharField(source="product.category.name", read_only=True)
    shop_name = serializers.CharField(source="shop.name", read_only=True)
    class Meta:
        model = ShopProduct
        fields = ["id", "shop", "shop_name", "product", "product_name", "product_name_bn", "unit", "image_url", "category_name", "price", "stock", "is_available", "updated_at"]
        read_only_fields = ["id"]

    def validate_shop(self, value):
        request = self.context.get("request")
        if request and value.owner_id != request.user.id:
            raise serializers.ValidationError("You can only manage inventory for your own shop.")
        return value

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError("Stock cannot be negative.")
        return value

class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="shop_product.product.name", read_only=True)
    product_name_bn = serializers.CharField(source="shop_product.product.name_bn", read_only=True)
    unit = serializers.CharField(source="shop_product.product.unit", read_only=True)
    price = serializers.DecimalField(source="shop_product.price", max_digits=10, decimal_places=2, read_only=True)
    image_url = serializers.CharField(source="shop_product.product.image_url", read_only=True)
    class Meta:
        model = CartItem
        fields = ["id", "shop_product", "product_name", "product_name_bn", "unit", "price", "image_url", "quantity"]

class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    shop_name = serializers.CharField(source="shop.name", read_only=True)
    shop_area_name = serializers.SerializerMethodField()
    class Meta: model = Cart; fields = ["id", "shop", "shop_name", "shop_area_name", "items"]
    def get_shop_area_name(self, obj):
        return obj.shop.area.name if obj.shop_id else ""

class OrderItemSerializer(serializers.ModelSerializer):
    class Meta: model = OrderItem; fields = ["product_name", "unit", "quantity", "unit_price", "line_total"]

class OrderStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source="changed_by.full_name", read_only=True)
    class Meta:
        model = OrderStatusHistory
        fields = ["status", "changed_by_name", "note", "created_at"]

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    history = OrderStatusHistorySerializer(many=True, read_only=True)
    has_review = serializers.SerializerMethodField()
    shop_name = serializers.CharField(source="shop.name", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True, allow_null=True)
    address_line = serializers.CharField(source="address.address_line", read_only=True)
    area_name = serializers.CharField(source="address.area.name", read_only=True)
    delivery_agent_name = serializers.CharField(source="delivery_agent.full_name", read_only=True, allow_null=True)
    class Meta:
        model = Order
        fields = ["id", "order_number", "shop_name", "customer_name", "customer_phone", "address_line", "area_name", "subtotal", "delivery_fee", "total", "payment_method", "payment_status", "status", "delivery_agent", "delivery_agent_name", "created_at", "items", "history", "has_review"]

    def get_has_review(self, obj):
        try:
            obj.review
        except Review.DoesNotExist:
            return False
        return True

class OrderHistorySerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    updated_by_name = serializers.CharField(source="changed_by.full_name", read_only=True)
    description = serializers.CharField(source="note", read_only=True)
    class Meta:
        model = OrderStatusHistory
        fields = ["id", "previous_status", "status", "status_label", "description", "location", "updated_by_name", "created_at"]

class ShipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shipment
        fields = ["courier_name", "tracking_number", "shipment_status", "shipped_at", "delivered_at", "external_reference"]
        read_only_fields = ["shipped_at", "delivered_at", "external_reference"]

class OrderTrackingSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    history = OrderHistorySerializer(many=True, read_only=True)
    shipment = ShipmentSerializer(read_only=True)
    shop_name = serializers.CharField(source="shop.name", read_only=True)
    delivery_address = serializers.SerializerMethodField()
    class Meta:
        model = Order
        fields = ["id", "order_number", "tracking_number", "shop_name", "subtotal", "delivery_fee", "total",
                  "payment_method", "payment_status", "status", "courier_name", "estimated_delivery",
                  "created_at", "updated_at", "delivery_address", "items", "shipment", "history"]
    def get_delivery_address(self, obj):
        request = self.context.get("request")
        return {
            "address_line": obj.address.address_line,
            "landmark": obj.address.landmark,
            "area": obj.address.area.name,
            "phone": obj.address.phone,
        } if request and request.user.is_authenticated and request.user.id == obj.customer_id else None

class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "order", "rating", "comment", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_order(self, order):
        user = self.context["request"].user
        if order.customer_id != user.id:
            raise serializers.ValidationError("You can only review your own orders.")
        if order.status != Order.Status.DELIVERED:
            raise serializers.ValidationError("Only delivered orders can be reviewed.")
        if Review.objects.filter(order=order).exists():
            raise serializers.ValidationError("This order has already been reviewed.")
        return order

    def create(self, validated):
        order = validated["order"]
        user = self.context["request"].user
        return Review.objects.create(customer=user, shop=order.shop, **validated)
