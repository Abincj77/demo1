from django.db import models
from customer.models import CustomUser

# Create your models here.


class ChatRoom(models.Model):
    """
    A room for conversation between participants.
    For Jobzitr, typically a private room between candidate and employer.
    """
    title = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_group = models.BooleanField(default=False)

    def __str__(self):
        return self.title or f"room-{self.pk}"


class Participant(models.Model):
    """
    Bridge model between ChatRoom and User.
    Stores membership + extra metadata.
    """
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="chat_participations")
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name="participants")
    joined_at = models.DateTimeField(auto_now_add=True)
    last_read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("user", "room")  # Prevent duplicates


class Message(models.Model):
    """
    A message sent in a chat room by a participant.
    """
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="messages")
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.sender} in {self.room}: {self.content[:20]}"