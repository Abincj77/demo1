from rest_framework import serializers
from .models import ChatRoom, Message, Participant
from customer.models import CustomUser

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ("id", "first_name", "last_name", "profile_pic")

class MessageSerializer(serializers.ModelSerializer):
    sender = UserSerializer(read_only=True)
    is_seen = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ("id", "room", "sender", "content", "created_at", "is_seen")

    def get_is_seen(self, obj):
        # message is considered seen if is_read is True
        return obj.is_read

class ChatRoomSerializer(serializers.ModelSerializer):
    participants = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = ChatRoom
        fields = ("id", "title", "is_group", "participants", "last_message", "created_at")

    def get_participants(self, obj):
        users = [p.user for p in obj.participants.select_related("user").all()]
        # add last_seen info
        serialized = []
        for u in users:
            data = UserSerializer(u).data
            participant = obj.participants.get(user=u)
            data["last_seen"] = participant.last_read_at
            data["online"] = getattr(u, "is_online", False)  # dynamic online status
            serialized.append(data)
        return serialized

    def get_last_message(self, obj):
        msg = obj.messages.order_by("-created_at").first()
        return MessageSerializer(msg).data if msg else None
