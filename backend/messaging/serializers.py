from rest_framework import serializers
from marketplace.models import Order, Shop, ShopProduct
from .models import Conversation, Message

MAX_MESSAGE_LENGTH = 2000


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    sender_role = serializers.CharField(source="sender.role", read_only=True)

    class Meta:
        model = Message
        fields = [
            "id",
            "conversation",
            "sender",
            "sender_name",
            "sender_role",
            "text",
            "is_read",
            "created_at",
        ]
        read_only_fields = fields

    def get_sender_name(self, obj):
        return obj.sender.full_name or obj.sender.username


class MessageCreateSerializer(serializers.Serializer):
    text = serializers.CharField(trim_whitespace=False, allow_blank=True)

    def validate_text(self, value):
        if not isinstance(value, str):
            raise serializers.ValidationError("Message text must be a string.")
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Message text cannot be empty.")
        if len(cleaned) > MAX_MESSAGE_LENGTH:
            raise serializers.ValidationError(
                f"Message text cannot exceed {MAX_MESSAGE_LENGTH} characters."
            )
        return cleaned


class ConversationProductSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source="product.id", read_only=True)
    name = serializers.CharField(source="product.name", read_only=True)
    name_bn = serializers.CharField(source="product.name_bn", read_only=True)
    unit = serializers.CharField(source="product.unit", read_only=True)
    image_url = serializers.CharField(source="product.image_url", read_only=True)

    class Meta:
        model = ShopProduct
        fields = ["id", "product_id", "name", "name_bn", "unit", "price", "image_url"]
        read_only_fields = fields


class ConversationOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ["id", "order_number", "status", "total", "created_at"]
        read_only_fields = fields


class ConversationSerializer(serializers.ModelSerializer):
    customer_name = serializers.SerializerMethodField()
    shop_name = serializers.CharField(source="shop.name", read_only=True)
    shop_area_name = serializers.CharField(source="shop.area.name", read_only=True)
    shop_owner_id = serializers.UUIDField(source="shop.owner_id", read_only=True)
    product_info = ConversationProductSerializer(source="product", read_only=True)
    order_info = ConversationOrderSerializer(source="order", read_only=True)
    latest_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    reported_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "customer",
            "customer_name",
            "shop",
            "shop_name",
            "shop_area_name",
            "shop_owner_id",
            "product",
            "product_info",
            "order",
            "order_info",
            "latest_message",
            "unread_count",
            "is_reported",
            "report_reason",
            "reported_at",
            "reported_by_name",
            "last_message_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_customer_name(self, obj):
        return obj.customer.full_name or obj.customer.username

    def get_reported_by_name(self, obj):
        if not obj.reported_by_id:
            return None
        return obj.reported_by.full_name or obj.reported_by.username

    def get_latest_message(self, obj):
        latest = obj.messages.select_related("sender").order_by("-created_at", "-id").first()
        if not latest:
            return None
        return MessageSerializer(latest).data

    def get_unread_count(self, obj):
        if hasattr(obj, "_unread_count"):
            return obj._unread_count
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return 0
        return (
            obj.messages.filter(is_read=False)
            .exclude(sender_id=request.user.id)
            .count()
        )


class ConversationStartSerializer(serializers.Serializer):
    shop = serializers.PrimaryKeyRelatedField(
        queryset=Shop.objects.filter(status=Shop.Status.APPROVED)
    )
    product = serializers.PrimaryKeyRelatedField(
        queryset=ShopProduct.objects.select_related("shop", "product"),
        required=False,
        allow_null=True,
    )
    order = serializers.PrimaryKeyRelatedField(
        queryset=Order.objects.select_related("shop", "customer"),
        required=False,
        allow_null=True,
    )

    def validate(self, attrs):
        request = self.context["request"]
        shop = attrs["shop"]
        product = attrs.get("product")
        order = attrs.get("order")

        if shop.owner_id == request.user.id:
            raise serializers.ValidationError(
                {"shop": "You cannot start a customer conversation with your own shop."}
            )
        if product is not None and product.shop_id != shop.id:
            raise serializers.ValidationError(
                {"product": "Selected product does not belong to this shop."}
            )
        if order is not None and (
            order.shop_id != shop.id or order.customer_id != request.user.id
        ):
            raise serializers.ValidationError(
                {"order": "Selected order does not belong to your account for this shop."}
            )
        return attrs


class ConversationUpdateSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(
        queryset=ShopProduct.objects.select_related("shop", "product"),
        required=False,
        allow_null=True,
    )
    order = serializers.PrimaryKeyRelatedField(
        queryset=Order.objects.select_related("shop", "customer"),
        required=False,
        allow_null=True,
    )

    def validate(self, attrs):
        conversation = self.context["conversation"]
        product = attrs.get("product")
        order = attrs.get("order")

        if product is not None and product.shop_id != conversation.shop_id:
            raise serializers.ValidationError(
                {"product": "Selected product does not belong to this shop."}
            )
        if order is not None and (
            order.shop_id != conversation.shop_id
            or order.customer_id != conversation.customer_id
        ):
            raise serializers.ValidationError(
                {"order": "Selected order does not match this conversation's customer and shop."}
            )
        return attrs


class ConversationReportSerializer(serializers.Serializer):
    reason = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )

    def validate_reason(self, value):
        return value.strip()


class ReportedConversationDetailSerializer(ConversationSerializer):
    messages = MessageSerializer(many=True, read_only=True)

    class Meta(ConversationSerializer.Meta):
        fields = ConversationSerializer.Meta.fields + ["messages"]
        read_only_fields = fields
