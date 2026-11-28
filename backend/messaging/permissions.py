from rest_framework.permissions import BasePermission
from marketplace.models import User


class IsConversationParticipant(BasePermission):
    """Allow access only to the conversation's customer or shop owner."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return obj.customer_id == user.id or obj.shop.owner_id == user.id


class IsReportedConversationAdmin(BasePermission):
    """Allow platform admins to inspect reported conversations only."""

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_staff or user.role == User.Role.ADMIN)
        )

    def has_object_permission(self, request, view, obj):
        return bool(self.has_permission(request, view) and obj.is_reported)
