import uuid
from django.conf import settings
from django.db import models


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer_conversations",
    )
    shop = models.ForeignKey(
        "marketplace.Shop",
        on_delete=models.CASCADE,
        related_name="conversations",
    )
    product = models.ForeignKey(
        "marketplace.ShopProduct",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    order = models.ForeignKey(
        "marketplace.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    is_reported = models.BooleanField(default=False)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reported_conversations",
    )
    report_reason = models.CharField(max_length=500, blank=True)
    reported_at = models.DateTimeField(null=True, blank=True)
    last_message_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "shop"],
                name="unique_customer_shop_conversation",
            )
        ]
        ordering = ["-last_message_at", "-updated_at", "-created_at"]
        indexes = [
            models.Index(fields=["customer", "-updated_at"], name="msg_conv_customer_idx"),
            models.Index(fields=["shop", "-updated_at"], name="msg_conv_shop_idx"),
            models.Index(fields=["is_reported", "-reported_at"], name="msg_conv_reported_idx"),
        ]

    def __str__(self):
        return f"Conversation({self.customer_id} <-> {self.shop_id})"


class Message(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
    )
    text = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["conversation", "created_at"], name="msg_conv_created_idx"),
            models.Index(fields=["conversation", "is_read"], name="msg_conv_read_idx"),
        ]

    def __str__(self):
        return f"Message({self.id} in {self.conversation_id})"
