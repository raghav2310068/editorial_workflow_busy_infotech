from rest_framework import serializers

from accounts.serializers import UserSerializer
from .models import Article, ArticleRevision, ArticleWriterAssignment, Section


class SectionSerializer(serializers.ModelSerializer):
    owning_editor = UserSerializer(read_only=True)
    owning_editor_id = serializers.IntegerField(write_only=True)
    assigned_writers = serializers.SerializerMethodField()

    class Meta:
        model = Section
        fields = (
            "id", "name", "description", "owning_editor", "owning_editor_id",
            "assigned_writers", "is_archived", "archived_at", "created_at", "updated_at",
        )
        read_only_fields = ("id", "is_archived", "archived_at", "created_at", "updated_at")

    def get_assigned_writers(self, obj):
        return [
            {
                "id": assignment.writer_id,
                "full_name": assignment.writer.full_name,
                "email": assignment.writer.email,
                "assigned_at": assignment.assigned_at,
            }
            for assignment in obj.assignments.select_related("writer").all()
        ]


class ArticleSerializer(serializers.ModelSerializer):
    section = SectionSerializer(read_only=True)
    section_id = serializers.IntegerField(write_only=True)
    author = UserSerializer(read_only=True)
    approved_by = UserSerializer(read_only=True)
    assigned_writers = serializers.SerializerMethodField()
    active_revision = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = (
            "id", "section", "section_id", "author", "assigned_writers", "title", "body",
            "status", "scheduled_for", "published_at", "approved_by", "approved_at",
            "created_at", "updated_at", "active_revision",
        )
        read_only_fields = (
            "id", "author", "status", "scheduled_for", "published_at", "approved_by",
            "approved_at", "created_at", "updated_at",
        )

    def get_assigned_writers(self, obj):
        return [
            {
                "id": assignment.writer_id,
                "full_name": assignment.writer.full_name,
                "email": assignment.writer.email,
                "slot": assignment.slot,
            }
            for assignment in obj.writer_assignments.select_related("writer").all()
        ]

    def get_active_revision(self, obj):
        revision = obj.active_revision
        return ArticleRevisionSerializer(revision).data if revision else None


class ArticleRevisionSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    approved_by = UserSerializer(read_only=True)

    class Meta:
        model = ArticleRevision
        fields = (
            "id", "revision_number", "created_by", "title", "body", "status",
            "scheduled_for", "published_at", "approved_by", "approved_at",
            "created_at", "updated_at",
        )
