from rest_framework import serializers

from .models import Notification, User


class UserSerializer(serializers.ModelSerializer):
    is_editor = serializers.BooleanField(read_only=True)
    is_writer = serializers.BooleanField(read_only=True)
    is_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "role", "is_editor", "is_writer", "is_admin")
        read_only_fields = ("id", "role")


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ("id", "message", "url", "created_at", "read_at")
