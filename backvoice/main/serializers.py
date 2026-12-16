from rest_framework import serializers

from .models import (
    ImaginedSpeechFile,
    Org,
    OrganizationSolicitation,
    Project,
    SyncEventLog,
    TimelineFile,
    User,
)


class OrgSerializer(serializers.ModelSerializer):
    member_count = serializers.IntegerField(source="members.count", read_only=True)
    project_count = serializers.IntegerField(source="projects.count", read_only=True)

    class Meta:
        model = Org
        fields = [
            "id",
            "name",
            "email",
            "website",
            "description",
            "member_count",
            "project_count",
            "created_at",
        ]
        read_only_fields = ["id", "created_at", "member_count", "project_count"]


class UserSerializer(serializers.ModelSerializer):
    org_name = serializers.CharField(source="org.name", read_only=True, default=None)
    password = serializers.CharField(write_only=True, required=False, min_length=6)

    class Meta:
        model = User
        fields = [
            "id",
            "name",
            "email",
            "password",
            "birthdate",
            "description",
            "org",
            "org_name",
            "created_at",
        ]
        read_only_fields = ["id", "created_at", "org_name"]

    def create(self, validated_data):
        raw_password = validated_data.pop("password", None)
        user = User(**validated_data)
        if raw_password:
            user.set_password(raw_password)
        else:
            user.set_password("changeme123")
        user.save()
        return user

    def update(self, instance, validated_data):
        raw_password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if raw_password:
            instance.set_password(raw_password)
        instance.save()
        return instance


class OrganizationSolicitationSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.name", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)
    org_name = serializers.CharField(source="org.name", read_only=True)

    class Meta:
        model = OrganizationSolicitation
        fields = [
            "id",
            "user",
            "user_name",
            "user_email",
            "org",
            "org_name",
            "message",
            "status",
            "created_at",
            "reviewed_at",
        ]
        read_only_fields = ["id", "status", "created_at", "reviewed_at", "user_name", "user_email", "org_name"]


class TimelineFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimelineFile
        fields = [
            "id",
            "imagined_speech_file",
            "timeline_name",
            "track_type",
            "label",
            "audio_label",
            "eeg_label",
            "modality",
            "start_time",
            "end_time",
            "order",
        ]
        read_only_fields = ["id"]


class ImaginedSpeechFileSerializer(serializers.ModelSerializer):
    timelines = TimelineFileSerializer(many=True, read_only=True)
    project_title = serializers.CharField(source="project.title", read_only=True, default=None)
    user_name = serializers.CharField(source="user.name", read_only=True, default=None)
    org_name = serializers.CharField(source="org.name", read_only=True, default=None)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = ImaginedSpeechFile
        fields = [
            "id",
            "file_code",
            "name",
            "creation_date",
            "total_size",
            "total_size_bytes",
            "archive_size_bytes",
            "path",
            "eeg_filename",
            "eeg_format",
            "eeg_device",
            "audio_filename",
            "audio_format",
            "compression",
            "sha256",
            "metadata_xml",
            "is_public",
            "project",
            "project_title",
            "user",
            "user_name",
            "org",
            "org_name",
            "timelines",
            "download_url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "file_code",
            "total_size",
            "total_size_bytes",
            "archive_size_bytes",
            "path",
            "sha256",
            "created_at",
            "updated_at",
        ]

    def get_download_url(self, obj: ImaginedSpeechFile) -> str:
        return f"/api/imagined-speech-files/{obj.id}/download/"


class ProjectSerializer(serializers.ModelSerializer):
    org_name = serializers.CharField(source="org.name", read_only=True, default=None)
    user_name = serializers.CharField(source="user.name", read_only=True, default=None)
    files_count = serializers.IntegerField(source="imagined_speech_files.count", read_only=True)
    imagined_speech_files = ImaginedSpeechFileSerializer(many=True, read_only=True)

    class Meta:
        model = Project
        fields = [
            "id",
            "title",
            "resume",
            "article",
            "authors",
            "status",
            "attachment",
            "org",
            "org_name",
            "user",
            "user_name",
            "files_count",
            "imagined_speech_files",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "org_name", "user_name", "files_count"]


class SyncEventLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = SyncEventLog
        fields = ["id", "topic", "event_type", "entity", "entity_id", "status", "payload", "created_at"]
