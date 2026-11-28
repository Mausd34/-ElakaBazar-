from django.urls import path
from .views import (
    AdminReportedConversationDetailView,
    AdminReportedConversationListView,
    ConversationDetailView,
    ConversationListCreateView,
    ConversationMarkReadView,
    ConversationMessagesView,
    ConversationOrdersView,
    ConversationReportView,
    UnreadCountView,
)

urlpatterns = [
    path("conversations/", ConversationListCreateView.as_view(), name="conversation-list-create"),
    path("conversations/<uuid:pk>/", ConversationDetailView.as_view(), name="conversation-detail"),
    path("conversations/<uuid:pk>/messages/", ConversationMessagesView.as_view(), name="conversation-messages"),
    path("conversations/<uuid:pk>/read/", ConversationMarkReadView.as_view(), name="conversation-mark-read"),
    path("conversations/<uuid:pk>/orders/", ConversationOrdersView.as_view(), name="conversation-orders"),
    path("conversations/<uuid:pk>/report/", ConversationReportView.as_view(), name="conversation-report"),
    path("unread-count/", UnreadCountView.as_view(), name="messaging-unread-count"),
    path("admin/reported/", AdminReportedConversationListView.as_view(), name="admin-reported-conversations"),
    path("admin/reported/<uuid:pk>/", AdminReportedConversationDetailView.as_view(), name="admin-reported-conversation-detail"),
]
