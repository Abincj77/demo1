from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from .models import ChatRoom, Message, Participant

class ChatConsumer(AsyncJsonWebsocketConsumer):

    async def connect(self):
        user = self.scope["user"]
        if not user.is_authenticated:
            await self.close()
            return
        await self.accept()

    async def receive_json(self, content):
        """
        Handle incoming WebSocket messages.
        """
        event_type = content.get("type")

        if event_type == "chat.message":
            await self.handle_message(content)

    async def handle_message(self, content):
        user = self.scope["user"]
        room_id = content.get("room")
        text = content.get("content")
        if not room_id or not text:
            return

        room = await database_sync_to_async(ChatRoom.objects.get)(id=room_id)

        participant_exists = await database_sync_to_async(
            room.participants.filter(user=user).exists
        )()
        if not participant_exists:
            return  # security: ignore non-participants

        message = await database_sync_to_async(Message.objects.create)(
            room=room, sender=user, content=text
        )

        # mark sender as seen
        await database_sync_to_async(message.is_read.__setattr__)("is_read", True)
        await database_sync_to_async(message.save)()

        # broadcast to all participants
        participants = await database_sync_to_async(list)(room.participants.all())
        for p in participants:
            group_name = f"user_{p.user.id}"
            await self.channel_layer.group_send(
                group_name,
                {
                    "type": "chat.message",
                    "message": {
                        "id": message.id,
                        "room": room.id,
                        "sender": user.id,
                        "content": message.content,
                        "created_at": str(message.created_at),
                    }
                }
            )

    async def chat_message(self, event):
        await self.send_json(event["message"])
