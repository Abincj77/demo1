from django.urls import path
from .views import ChatRoomListCreateView, MessageListView, MarkMessagesReadView

urlpatterns = [
    path("rooms/", ChatRoomListCreateView.as_view(), name="chat_rooms"),
    path("rooms/<int:room_id>/messages/", MessageListView.as_view(), name="chat_messages"),
    path("rooms/<int:room_id>/mark-read/", MarkMessagesReadView.as_view(), name="mark_read"),
]