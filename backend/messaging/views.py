from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from marketplace.models import Order
from .models import Conversation, Message
from .permissions import IsConversationParticipant, IsReportedConversationAdmin
from .serializers import (
    ConversationOrderSerializer,
    ConversationReportSerializer,
    ConversationSerializer,
    ConversationStartSerializer,
    ConversationUpdateSerializer,
    MessageCreateSerializer,
    MessageSerializer,
    ReportedConversationDetailSerializer,
)


def _participant_queryset(user):
    return (
        Conversation.objects.filter(Q(customer=user) | Q(shop__owner=user))
        .select_related(
            "customer",
            "shop",
            "shop__area",
            "shop__owner",
            "product",
            "product__product",
            "order",
            "reported_by",
        )
        .annotate(
            _unread_count=Count(
                "messages",
                filter=Q(messages__is_read=False) & ~Q(messages__sender_id=user.id),
            )
        )
    )


class ConversationListCreateView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ConversationSerializer

    def get_queryset(self):
        user = self.request.user
        qs = _participant_queryset(user)
        role_filter = self.request.query_params.get("role")
        shop_id = self.request.query_params.get("shop")
        if role_filter == "customer":
            qs = qs.filter(customer=user)
        elif role_filter == "shopkeeper":
            qs = qs.filter(shop__owner=user)
        if shop_id:
            qs = qs.filter(shop_id=shop_id)
        return qs.order_by("-last_message_at", "-updated_at", "-created_at")

    def post(self, request):
        serializer = ConversationStartSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        shop = serializer.validated_data["shop"]
        product = serializer.validated_data.get("product")
        order = serializer.validated_data.get("order")

        try:
            with transaction.atomic():
                conversation, created = Conversation.objects.get_or_create(
                    customer=request.user,
                    shop=shop,
                    defaults={"product": product, "order": order},
                )
        except IntegrityError:
            conversation = Conversation.objects.get(customer=request.user, shop=shop)
            created = False

        if not created:
            update_fields = []
            if "product" in serializer.validated_data and product is not None:
                conversation.product = product
                update_fields.append("product")
            if "order" in serializer.validated_data and order is not None:
                conversation.order = order
                update_fields.append("order")
            if update_fields:
                update_fields.append("updated_at")
                conversation.save(update_fields=update_fields)

        conversation = _participant_queryset(request.user).get(pk=conversation.pk)
        return Response(
            ConversationSerializer(conversation, context={"request": request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ConversationDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsConversationParticipant]

    def get_object(self, request, pk):
        conversation = get_object_or_404(_participant_queryset(request.user), pk=pk)
        self.check_object_permissions(request, conversation)
        return conversation

    def get(self, request, pk):
        conversation = self.get_object(request, pk)
        return Response(
            ConversationSerializer(conversation, context={"request": request}).data
        )

    def patch(self, request, pk):
        conversation = self.get_object(request, pk)
        serializer = ConversationUpdateSerializer(
            data=request.data, context={"conversation": conversation}
        )
        serializer.is_valid(raise_exception=True)
        update_fields = []
        if "product" in serializer.validated_data:
            conversation.product = serializer.validated_data["product"]
            update_fields.append("product")
        if "order" in serializer.validated_data:
            conversation.order = serializer.validated_data["order"]
            update_fields.append("order")
        if update_fields:
            update_fields.append("updated_at")
            conversation.save(update_fields=update_fields)
        conversation = _participant_queryset(request.user).get(pk=conversation.pk)
        return Response(
            ConversationSerializer(conversation, context={"request": request}).data
        )


class ConversationMessagesView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsConversationParticipant]
    serializer_class = MessageSerializer
    pagination_class = None

    def get_conversation(self):
        conversation = get_object_or_404(
            _participant_queryset(self.request.user), pk=self.kwargs["pk"]
        )
        self.check_object_permissions(self.request, conversation)
        return conversation

    def get_queryset(self):
        conversation = self.get_conversation()
        return (
            Message.objects.filter(conversation=conversation)
            .select_related("sender")
            .order_by("created_at", "id")
        )

    def create(self, request, *args, **kwargs):
        conversation = self.get_conversation()
        serializer = MessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            message = Message.objects.create(
                conversation=conversation,
                sender=request.user,
                text=serializer.validated_data["text"],
            )
            conversation.last_message_at = message.created_at
            conversation.save(update_fields=["last_message_at", "updated_at"])

        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationMarkReadView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsConversationParticipant]

    def post(self, request, pk):
        conversation = get_object_or_404(_participant_queryset(request.user), pk=pk)
        self.check_object_permissions(request, conversation)
        updated = (
            Message.objects.filter(conversation=conversation, is_read=False)
            .exclude(sender_id=request.user.id)
            .update(is_read=True)
        )
        return Response({"updated": updated, "unread_count": 0})


class ConversationOrdersView(APIView):
    """List orders belonging to this conversation's customer and shop for linking."""

    permission_classes = [permissions.IsAuthenticated, IsConversationParticipant]

    def get(self, request, pk):
        conversation = get_object_or_404(_participant_queryset(request.user), pk=pk)
        self.check_object_permissions(request, conversation)
        orders = Order.objects.filter(
            customer_id=conversation.customer_id,
            shop_id=conversation.shop_id,
        ).order_by("-created_at")
        return Response(ConversationOrderSerializer(orders, many=True).data)


class UnreadCountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        base = Message.objects.filter(is_read=False).exclude(sender_id=user.id)
        as_customer = base.filter(conversation__customer=user).count()
        as_shopkeeper = base.filter(conversation__shop__owner=user).count()
        total = base.filter(
            Q(conversation__customer=user) | Q(conversation__shop__owner=user)
        ).count()
        return Response(
            {
                "unread_count": total,
                "customer_unread": as_customer,
                "shopkeeper_unread": as_shopkeeper,
            }
        )


class ConversationReportView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsConversationParticipant]

    def post(self, request, pk):
        conversation = get_object_or_404(_participant_queryset(request.user), pk=pk)
        self.check_object_permissions(request, conversation)
        serializer = ConversationReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data["reason"] or "Reported by participant"

        conversation.is_reported = True
        conversation.reported_by = request.user
        conversation.report_reason = reason
        conversation.reported_at = timezone.now()
        conversation.save(
            update_fields=[
                "is_reported",
                "reported_by",
                "report_reason",
                "reported_at",
                "updated_at",
            ]
        )
        conversation = _participant_queryset(request.user).get(pk=conversation.pk)
        return Response(
            ConversationSerializer(conversation, context={"request": request}).data
        )


class AdminReportedConversationListView(generics.ListAPIView):
    permission_classes = [IsReportedConversationAdmin]
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return (
            Conversation.objects.filter(is_reported=True)
            .select_related(
                "customer",
                "shop",
                "shop__area",
                "shop__owner",
                "product",
                "product__product",
                "order",
                "reported_by",
            )
            .order_by("-reported_at", "-updated_at")
        )


class AdminReportedConversationDetailView(generics.RetrieveAPIView):
    permission_classes = [IsReportedConversationAdmin]
    serializer_class = ReportedConversationDetailSerializer

    def get_queryset(self):
        return (
            Conversation.objects.filter(is_reported=True)
            .select_related(
                "customer",
                "shop",
                "shop__area",
                "shop__owner",
                "product",
                "product__product",
                "order",
                "reported_by",
            )
            .prefetch_related("messages__sender")
        )
