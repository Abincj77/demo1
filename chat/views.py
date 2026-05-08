from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .models import ChatRoom, Message, Participant
from .serializers import ChatRoomSerializer, MessageSerializer
from django.db.models import Q
from django.utils import timezone

# ---- Create or list chat rooms ----
class ChatRoomListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rooms = ChatRoom.objects.filter(participants__user=request.user).distinct()
        serializer = ChatRoomSerializer(rooms, many=True)
        return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})

    def post(self, request):
        # private chat: find existing room between two users
        user_ids = request.data.get("user_ids", [])  # list of user IDs
        is_group = request.data.get("is_group", False)
        title = request.data.get("title", "")

        if not is_group and len(user_ids) != 1:
            return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message": "Private chat must have exactly 1 other user"})

        if not is_group:
            other_user_id = user_ids[0]
            # check if room exists
            existing = ChatRoom.objects.filter(
                is_group=False,
                participants__user=request.user
            ).filter(participants__user_id=other_user_id).first()
            if existing:
                serializer = ChatRoomSerializer(existing)
                return Response(serializer.data)

        # create room
        room = ChatRoom.objects.create(title=title, is_group=is_group)
        Participant.objects.create(room=room, user=request.user)
        for uid in user_ids:
            Participant.objects.create(room=room, user_id=uid)
        serializer = ChatRoomSerializer(room)
        return Response({"status":"success","response_code":status.HTTP_201_CREATED,"message":"Room created successfully","data":serializer.data})

# ---- List messages in a room ----
class MessageListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, room_id):
        try:
            room = ChatRoom.objects.get(id=room_id)
        except ChatRoom.DoesNotExist:
            return Response({"status":"failed","response_code":status.HTTP_404_NOT_FOUND,"message": "Room not found"})

        # check participant
        if not room.participants.filter(user=request.user).exists():
            return Response({"status":"failed","response_code":status.HTTP_403_FORBIDDEN,"error": "Not a participant"})

        messages = room.messages.order_by("created_at")
        serializer = MessageSerializer(messages, many=True)
        return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})

# ---- Mark messages as read ----
class MarkMessagesReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, room_id):
        try:
            room = ChatRoom.objects.get(id=room_id)
        except ChatRoom.DoesNotExist:
            return Response({"status":"failed","response_code":status.HTTP_404_NOT_FOUND,"error": "Room not found"})

        # check participant
        participant = room.participants.filter(user=request.user).first()
        if not participant:
            return Response({"status":"failed","response_code":status.HTTP_403_FORBIDDEN,"message": "Not a participant"})

        # mark all unread messages in the room as read
        room.messages.filter(is_read=False).exclude(sender=request.user).update(is_read=True)
        # update participant last_read_at
        participant.last_read_at = timezone.now()
        participant.save()

        return Response({"status": "success","response_code":status.HTTP_200_OK,"message":"Message read successfully"})
