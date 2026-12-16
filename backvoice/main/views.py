from __future__ import annotations

import json
import os
import tempfile
import uuid
import zipfile
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from unpv import (
    SUPPORTED_AUDIO_FORMATS,
    SUPPORTED_EEG_FORMATS,
    TimeSegment,
    UnpvValidationError,
    inspect_unpv,
    pack_unpv_from_bytes,
    update_unpv_metadata,
    validate_unpv,
)
from unpv.spec import sha256_bytes

from .kafka_pipeline import publish_event
from .models import (
    ImaginedSpeechFile,
    Org,
    OrganizationSolicitation,
    Project,
    SyncEventLog,
    TimelineFile,
    User,
    UserToken,
)
from .serializers import (
    ImaginedSpeechFileSerializer,
    OrgSerializer,
    OrganizationSolicitationSerializer,
    ProjectSerializer,
    SyncEventLogSerializer,
    TimelineFileSerializer,
    UserSerializer,
)


def _parse_timelines_payload(raw_timelines) -> list[dict]:
    if not raw_timelines:
        return []
    if isinstance(raw_timelines, str):
        parsed = json.loads(raw_timelines)
        if not isinstance(parsed, list):
            raise ValueError("timelines JSON must be a list of segments.")
        return parsed
    if isinstance(raw_timelines, list):
        return raw_timelines
    raise ValueError("timelines must be a JSON array or list.")


def _segments_from_dicts(items: list[dict]) -> list[TimeSegment]:
    segments: list[TimeSegment] = []
    for idx, item in enumerate(items, start=1):
        seg = TimeSegment(
            start_time=str(item.get("start_time", "")).strip(),
            end_time=str(item.get("end_time", "")).strip(),
            timeline=str(item.get("timeline_name") or item.get("timeline") or "Timeline #01").strip(),
            track_type=str(item.get("track_type") or "aligned").strip(),
            label=str(item.get("label") or "").strip(),
            audio_label=str(item.get("audio_label") or f"AUDIO {idx:02d}").strip(),
            eeg_label=str(item.get("eeg_label") or f"EEG {idx:02d}").strip(),
            modality=str(item.get("modality") or "imagined").strip(),
            order=int(item.get("order") or idx),
        )
        seg.validate()
        segments.append(seg)
    return segments


def _sync_timeline_rows(speech_file: ImaginedSpeechFile, segments: list[TimeSegment]) -> None:
    speech_file.timelines.all().delete()
    rows = [
        TimelineFile(
            imagined_speech_file=speech_file,
            timeline_name=seg.timeline,
            track_type=seg.track_type,
            label=seg.label,
            audio_label=seg.audio_label,
            eeg_label=seg.eeg_label,
            modality=seg.modality,
            start_time=seg.start_time,
            end_time=seg.end_time,
            order=seg.order,
        )
        for seg in segments
    ]
    if rows:
        TimelineFile.objects.bulk_create(rows)


def _resolve_user(request, explicit_user_id=None) -> User | None:
    if explicit_user_id:
        return User.objects.filter(pk=explicit_user_id).first()
    if isinstance(getattr(request, "user", None), User):
        return request.user
    return None


@api_view(["GET"])
def health_view(request):
    """Health check endpoint verifying database connectivity and runtime status."""
    db_ok = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        db_ok = False

    return Response(
        {
            "status": "ok" if db_ok else "degraded",
            "database": "connected" if db_ok else "error",
            "kafka_enabled": bool(getattr(settings, "KAFKA_ENABLED", False)),
            "unpv_supported_eeg_formats": list(SUPPORTED_EEG_FORMATS.keys()),
            "unpv_supported_audio_formats": list(SUPPORTED_AUDIO_FORMATS.keys()),
        },
        status=status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@api_view(["GET"])
def dashboard_stats_view(request):
    """Aggregated statistics for the unespVoice dashboard."""
    user = _resolve_user(request)
    total_projects = Project.objects.count()
    active_projects = Project.objects.filter(status=Project.STATUS_ACTIVE).count()
    total_files = ImaginedSpeechFile.objects.count()
    total_orgs = Org.objects.count()
    total_users = User.objects.count()
    total_timelines = TimelineFile.objects.count()
    total_raw_bytes = sum(ImaginedSpeechFile.objects.values_list("total_size_bytes", flat=True))
    total_archive_bytes = sum(ImaginedSpeechFile.objects.values_list("archive_size_bytes", flat=True))

    format_breakdown: dict[str, int] = {}
    for fmt in ImaginedSpeechFile.objects.values_list("eeg_format", flat=True):
        key = fmt or "UNKNOWN"
        format_breakdown[key] = format_breakdown.get(key, 0) + 1

    my_projects_count = Project.objects.filter(user=user).count() if user else 0
    my_files_count = ImaginedSpeechFile.objects.filter(user=user).count() if user else 0

    return Response(
        {
            "total_projects": total_projects,
            "active_projects": active_projects,
            "my_projects": my_projects_count,
            "total_imagined_speech_files": total_files,
            "my_imagined_speech_files": my_files_count,
            "total_organizations": total_orgs,
            "total_users": total_users,
            "total_timelines": total_timelines,
            "total_raw_bytes": total_raw_bytes,
            "total_archive_bytes": total_archive_bytes,
            "compression_ratio": round(total_archive_bytes / total_raw_bytes, 3) if total_raw_bytes else 1.0,
            "eeg_format_breakdown": format_breakdown,
            "recent_events": SyncEventLogSerializer(SyncEventLog.objects.all()[:8], many=True).data,
        }
    )


@api_view(["POST"])
def auth_register_view(request):
    """Register a new researcher account and return an auth token."""
    email = (request.data.get("email") or "").strip().lower()
    name = (request.data.get("name") or "").strip() or (email.split("@")[0] if email else "")
    password = request.data.get("password") or ""
    if not email or not password:
        return Response({"detail": "Email and password are required."}, status=status.HTTP_400_BAD_REQUEST)
    if User.objects.filter(email__iexact=email).exists():
        return Response({"detail": "A user with this email already exists."}, status=status.HTTP_400_BAD_REQUEST)

    org = None
    org_id = request.data.get("org")
    if org_id:
        org = Org.objects.filter(pk=org_id).first()

    user = User(
        name=name,
        email=email,
        birthdate=request.data.get("birthdate") or None,
        description=(request.data.get("description") or "").strip(),
        org=org,
    )
    user.set_password(password)
    user.save()
    token = UserToken.issue_for(user)
    publish_event("user.registered", "User", user.id, {"email": user.email, "name": user.name})
    return Response({"token": token.key, "user": UserSerializer(user).data}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def auth_login_view(request):
    """Authenticate an existing researcher by email and password."""
    email = (request.data.get("email") or "").strip().lower()
    password = request.data.get("password") or ""
    user = User.objects.filter(email__iexact=email).first()
    if not user or not user.verify_password(password):
        return Response({"detail": "Invalid email or password."}, status=status.HTTP_401_UNAUTHORIZED)

    token = UserToken.issue_for(user)
    return Response({"token": token.key, "user": UserSerializer(user).data})


@api_view(["GET", "PATCH"])
def auth_me_view(request):
    """Return or update the authenticated researcher's profile."""
    if not isinstance(getattr(request, "user", None), User):
        return Response({"detail": "Authentication credentials were not provided."}, status=status.HTTP_401_UNAUTHORIZED)
    user: User = request.user
    if request.method == "PATCH":
        serializer = UserSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
    return Response(UserSerializer(user).data)


@api_view(["POST"])
def auth_logout_view(request):
    """Revoke the current authentication token."""
    if isinstance(getattr(request, "auth", None), UserToken):
        request.auth.delete()
    return Response({"detail": "Logged out successfully."})


@api_view(["GET"])
def dataset_export_view(request):
    """
    Public machine-readable manifest for third-party AI/ML pipelines (Section 2.6).
    Filters by `project`, `org`, `eeg_format`, and `search`.
    """
    qs = ImaginedSpeechFile.objects.filter(is_public=True).select_related("project", "org", "user")
    project_id = request.query_params.get("project")
    org_id = request.query_params.get("org")
    eeg_format = request.query_params.get("eeg_format")
    search = request.query_params.get("search")

    if project_id:
        qs = qs.filter(project_id=project_id)
    if org_id:
        qs = qs.filter(org_id=org_id)
    if eeg_format:
        qs = qs.filter(eeg_format__iexact=eeg_format)
    if search:
        qs = qs.filter(
            Q(name__icontains=search)
            | Q(eeg_filename__icontains=search)
            | Q(audio_filename__icontains=search)
            | Q(project__title__icontains=search)
        )

    items = []
    for f in qs:
        items.append(
            {
                "id": f.id,
                "file_code": f.file_code,
                "name": f.name,
                "creation_date": str(f.creation_date),
                "total_size": f.total_size,
                "total_size_bytes": f.total_size_bytes,
                "compression": f.compression,
                "sha256": f.sha256,
                "eeg": {"filename": f.eeg_filename, "format": f.eeg_format, "device": f.eeg_device},
                "audio": {"filename": f.audio_filename, "format": f.audio_format},
                "project": {"id": f.project_id, "title": f.project.title} if f.project else None,
                "organization": {"id": f.org_id, "name": f.org.name} if f.org else None,
                "endpoints": {
                    "unpv": request.build_absolute_uri(f"/api/imagined-speech-files/{f.id}/download/"),
                    "metadata_xml": request.build_absolute_uri(f"/api/imagined-speech-files/{f.id}/metadata-xml/"),
                    "raw_eeg": request.build_absolute_uri(f"/api/imagined-speech-files/{f.id}/raw/eeg/"),
                    "raw_audio": request.build_absolute_uri(f"/api/imagined-speech-files/{f.id}/raw/audio/"),
                },
                "timelines": TimelineFileSerializer(f.timelines.all(), many=True).data,
            }
        )

    return Response({"format": "unespVoice-dataset-manifest/1.0", "count": len(items), "packages": items})


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.select_related("org").all()
    serializer_class = UserSerializer


class OrgViewSet(viewsets.ModelViewSet):
    queryset = Org.objects.all()
    serializer_class = OrgSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        mine = self.request.query_params.get("mine")
        search = self.request.query_params.get("search")
        user = _resolve_user(self.request)
        if mine in {"1", "true", "True"} and user and user.org_id:
            qs = qs.filter(id=user.org_id)
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(email__icontains=search))
        return qs

    def perform_create(self, serializer):
        org = serializer.save()
        publish_event("org.created", "Org", org.id, {"name": org.name, "email": org.email})


class OrganizationSolicitationViewSet(viewsets.ModelViewSet):
    queryset = OrganizationSolicitation.objects.select_related("user", "org").all()
    serializer_class = OrganizationSolicitationSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        org_id = self.request.query_params.get("org")
        if status_filter:
            qs = qs.filter(status=status_filter)
        if org_id:
            qs = qs.filter(org_id=org_id)
        return qs

    def perform_create(self, serializer):
        solicitation = serializer.save()
        publish_event(
            "org.solicitation.created",
            "OrganizationSolicitation",
            solicitation.id,
            {"user_id": solicitation.user_id, "org_id": solicitation.org_id},
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        solicitation = self.get_object()
        solicitation.status = OrganizationSolicitation.STATUS_APPROVED
        solicitation.reviewed_at = timezone.now()
        solicitation.save(update_fields=["status", "reviewed_at"])
        solicitation.user.org = solicitation.org
        solicitation.user.save(update_fields=["org"])
        publish_event(
            "org.solicitation.approved",
            "OrganizationSolicitation",
            solicitation.id,
            {"user_id": solicitation.user_id, "org_id": solicitation.org_id},
        )
        return Response(self.get_serializer(solicitation).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        solicitation = self.get_object()
        solicitation.status = OrganizationSolicitation.STATUS_REJECTED
        solicitation.reviewed_at = timezone.now()
        solicitation.save(update_fields=["status", "reviewed_at"])
        return Response(self.get_serializer(solicitation).data)


class ProjectViewSet(viewsets.ModelViewSet):
    queryset = Project.objects.select_related("org", "user").prefetch_related("imagined_speech_files__timelines").all()
    serializer_class = ProjectSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        mine = self.request.query_params.get("mine")
        search = self.request.query_params.get("search")
        org_id = self.request.query_params.get("org")
        user_id = self.request.query_params.get("user")

        if status_filter:
            qs = qs.filter(status=status_filter)
        if org_id:
            qs = qs.filter(org_id=org_id)
        if user_id:
            qs = qs.filter(user_id=user_id)
        if mine in {"1", "true", "True"}:
            user = _resolve_user(self.request)
            if user:
                qs = qs.filter(user=user)
        if search:
            qs = qs.filter(
                Q(title__icontains=search) | Q(resume__icontains=search) | Q(authors__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        user = _resolve_user(self.request, self.request.data.get("user"))
        org = serializer.validated_data.get("org") or (user.org if user else None)
        project = serializer.save(user=user, org=org)
        publish_event("project.created", "Project", project.id, {"title": project.title})


class ImaginedSpeechFileViewSet(viewsets.ModelViewSet):
    queryset = ImaginedSpeechFile.objects.select_related("project", "user", "org").prefetch_related("timelines").all()
    serializer_class = ImaginedSpeechFileSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = super().get_queryset()
        mine = self.request.query_params.get("mine")
        project_id = self.request.query_params.get("project")
        org_id = self.request.query_params.get("org")
        search = self.request.query_params.get("search")
        eeg_format = self.request.query_params.get("eeg_format")

        if mine in {"1", "true", "True"}:
            user = _resolve_user(self.request)
            if user:
                qs = qs.filter(user=user)
        if project_id:
            qs = qs.filter(project_id=project_id)
        if org_id:
            qs = qs.filter(org_id=org_id)
        if eeg_format:
            qs = qs.filter(eeg_format__iexact=eeg_format)
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(eeg_filename__icontains=search)
                | Q(audio_filename__icontains=search)
                | Q(eeg_device__icontains=search)
                | Q(project__title__icontains=search)
            )
        return qs

    @action(detail=False, methods=["post"], url_path="pack")
    def pack(self, request):
        """
        Package untouched raw EEG + Audio files + Temporal Track timestamps into a
        lossless `.unpv` container and store it in the platform.
        """
        eeg_upload = request.FILES.get("eeg_file")
        audio_upload = request.FILES.get("audio_file")
        if not eeg_upload or not audio_upload:
            return Response(
                {"detail": "Both 'eeg_file' and 'audio_file' multipart uploads are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            raw_timelines = _parse_timelines_payload(request.data.get("timelines"))
            segments = _segments_from_dicts(raw_timelines)
        except (ValueError, json.JSONDecodeError, UnpvValidationError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        compression = (
            request.data.get("compression") or getattr(settings, "UNPV_DEFAULT_COMPRESSION", "deflate")
        ).strip()
        eeg_device = (request.data.get("eeg_device") or "").strip()
        base_name = (request.data.get("name") or Path(eeg_upload.name).stem).strip()
        if not base_name.endswith(".unpv"):
            package_name = f"{base_name}.unpv"
        else:
            package_name = base_name

        file_code = str(uuid.uuid4())
        rel_path = f"unpv_packages/{file_code}_{Path(package_name).name}"
        dest_path = Path(settings.MEDIA_ROOT) / rel_path

        try:
            metadata = pack_unpv_from_bytes(
                output_path=dest_path,
                eeg_filename=eeg_upload.name,
                eeg_bytes=eeg_upload.read(),
                audio_filename=audio_upload.name,
                audio_bytes=audio_upload.read(),
                times=segments,
                package_name=package_name,
                eeg_device=eeg_device,
                compression=compression,
            )
            info = inspect_unpv(dest_path)
            with zipfile.ZipFile(dest_path, "r") as zf:
                xml_text = zf.read("metadata.xml").decode("utf-8")
        except UnpvValidationError as exc:
            if dest_path.exists():
                dest_path.unlink()
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        user = _resolve_user(request, request.data.get("user"))
        project = Project.objects.filter(pk=request.data.get("project")).first() if request.data.get("project") else None
        org = (
            Org.objects.filter(pk=request.data.get("org")).first()
            if request.data.get("org")
            else (project.org if project and project.org else (user.org if user else None))
        )
        is_public = str(request.data.get("is_public", "true")).lower() in {"1", "true", "yes"}

        speech_file = ImaginedSpeechFile.objects.create(
            file_code=file_code,
            name=metadata.name,
            total_size=metadata.total_size,
            total_size_bytes=metadata.total_size_bytes,
            archive_size_bytes=info.archive_size_bytes,
            unpv_file=rel_path,
            path=rel_path,
            eeg_filename=metadata.eeg_file.filename if metadata.eeg_file else eeg_upload.name,
            eeg_format=metadata.eeg_file.file_format if metadata.eeg_file else "",
            eeg_device=eeg_device,
            audio_filename=metadata.audio_file.filename if metadata.audio_file else audio_upload.name,
            audio_format=metadata.audio_file.file_format if metadata.audio_file else "",
            compression=metadata.compression,
            sha256=sha256_bytes(dest_path.read_bytes()),
            metadata_xml=xml_text,
            is_public=is_public,
            project=project,
            user=user,
            org=org,
        )
        _sync_timeline_rows(speech_file, segments)
        publish_event(
            "unpv.packed",
            "ImaginedSpeechFile",
            speech_file.id,
            {"name": speech_file.name, "sha256": speech_file.sha256, "timelines": len(segments)},
        )
        return Response(self.get_serializer(speech_file).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="upload-unpv")
    def upload_unpv(self, request):
        """Upload an existing `.unpv` archive, validate SHA-256 & XML metadata, and register it."""
        unpv_upload = request.FILES.get("unpv_file")
        if not unpv_upload:
            return Response({"detail": "'unpv_file' upload is required."}, status=status.HTTP_400_BAD_REQUEST)

        file_code = str(uuid.uuid4())
        safe_name = Path(unpv_upload.name).name
        if not safe_name.endswith(".unpv"):
            safe_name = f"{safe_name}.unpv"
        rel_path = f"unpv_packages/{file_code}_{safe_name}"
        dest_path = Path(settings.MEDIA_ROOT) / rel_path
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        raw_bytes = unpv_upload.read()
        dest_path.write_bytes(raw_bytes)

        try:
            info = validate_unpv(dest_path)
            with zipfile.ZipFile(dest_path, "r") as zf:
                xml_text = zf.read("metadata.xml").decode("utf-8")
        except (UnpvValidationError, KeyError, zipfile.BadZipFile) as exc:
            if dest_path.exists():
                dest_path.unlink()
            return Response({"detail": f"Invalid .unpv file: {exc}"}, status=status.HTTP_400_BAD_REQUEST)

        meta = info.metadata
        user = _resolve_user(request, request.data.get("user"))
        project = Project.objects.filter(pk=request.data.get("project")).first() if request.data.get("project") else None
        org = (
            Org.objects.filter(pk=request.data.get("org")).first()
            if request.data.get("org")
            else (project.org if project and project.org else (user.org if user else None))
        )
        is_public = str(request.data.get("is_public", "true")).lower() in {"1", "true", "yes"}

        speech_file = ImaginedSpeechFile.objects.create(
            file_code=file_code,
            name=meta.name or safe_name,
            total_size=meta.total_size,
            total_size_bytes=meta.total_size_bytes,
            archive_size_bytes=info.archive_size_bytes,
            unpv_file=rel_path,
            path=rel_path,
            eeg_filename=meta.eeg_file.filename if meta.eeg_file else "",
            eeg_format=meta.eeg_file.file_format if meta.eeg_file else "",
            eeg_device=meta.eeg_file.device if meta.eeg_file else "",
            audio_filename=meta.audio_file.filename if meta.audio_file else "",
            audio_format=meta.audio_file.file_format if meta.audio_file else "",
            compression=meta.compression,
            sha256=sha256_bytes(raw_bytes),
            metadata_xml=xml_text,
            is_public=is_public,
            project=project,
            user=user,
            org=org,
        )
        _sync_timeline_rows(speech_file, meta.times)
        publish_event(
            "unpv.uploaded",
            "ImaginedSpeechFile",
            speech_file.id,
            {"name": speech_file.name, "sha256": speech_file.sha256},
        )
        return Response(self.get_serializer(speech_file).data, status=status.HTTP_201_CREATED)

    def _stored_path(self, obj: ImaginedSpeechFile) -> Path | None:
        if obj.unpv_file and hasattr(obj.unpv_file, "path"):
            p = Path(obj.unpv_file.path)
            if p.is_file():
                return p
        if obj.path:
            p = Path(settings.MEDIA_ROOT) / obj.path
            if p.is_file():
                return p
        return None

    @action(detail=True, methods=["get"])
    def inspect(self, request, pk=None):
        obj = self.get_object()
        p = self._stored_path(obj)
        if not p:
            return Response({"detail": "Stored .unpv file not found on disk."}, status=status.HTTP_404_NOT_FOUND)
        try:
            info = inspect_unpv(p)
        except UnpvValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "id": obj.id,
                "name": info.metadata.name,
                "creation_date": info.metadata.creation_date,
                "total_size": info.metadata.total_size,
                "total_size_bytes": info.metadata.total_size_bytes,
                "archive_size_bytes": info.archive_size_bytes,
                "compression": info.metadata.compression,
                "integrity_ok": info.integrity_ok,
                "entries": info.entries,
                "eeg_file": info.metadata.eeg_file.__dict__ if info.metadata.eeg_file else None,
                "audio_file": info.metadata.audio_file.__dict__ if info.metadata.audio_file else None,
                "times": [seg.__dict__ for seg in info.metadata.times],
                "warnings": info.warnings,
            }
        )

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        obj = self.get_object()
        p = self._stored_path(obj)
        if not p:
            return Response({"detail": "Stored .unpv file not found."}, status=status.HTTP_404_NOT_FOUND)
        response = HttpResponse(p.read_bytes(), content_type="application/octet-stream")
        response["Content-Disposition"] = f'attachment; filename="{Path(obj.name).name}"'
        return response

    @action(detail=True, methods=["get"], url_path="metadata-xml")
    def metadata_xml(self, request, pk=None):
        obj = self.get_object()
        p = self._stored_path(obj)
        if p:
            with zipfile.ZipFile(p, "r") as zf:
                xml_bytes = zf.read("metadata.xml")
            return HttpResponse(xml_bytes, content_type="application/xml; charset=utf-8")
        return HttpResponse(obj.metadata_xml or "<file/>", content_type="application/xml; charset=utf-8")

    @action(detail=True, methods=["get"], url_path=r"raw/(?P<kind>eeg|audio)")
    def download_raw(self, request, pk=None, kind: str = "eeg"):
        obj = self.get_object()
        p = self._stored_path(obj)
        if not p:
            return Response({"detail": "Stored .unpv file not found."}, status=status.HTTP_404_NOT_FOUND)
        info = inspect_unpv(p)
        member = info.eeg_entry if kind == "eeg" else info.audio_entry
        if not member:
            return Response({"detail": f"No raw {kind} file in archive."}, status=status.HTTP_404_NOT_FOUND)
        with zipfile.ZipFile(p, "r") as zf:
            raw_bytes = zf.read(member)
        response = HttpResponse(raw_bytes, content_type="application/octet-stream")
        response["Content-Disposition"] = f'attachment; filename="{Path(member).name}"'
        return response

    @action(detail=True, methods=["put", "post"], url_path="timelines")
    def update_timelines(self, request, pk=None):
        """Replace timelines for a .unpv package and update metadata.xml losslessly."""
        obj = self.get_object()
        raw_items = request.data.get("timelines") if isinstance(request.data, dict) else request.data
        try:
            items = _parse_timelines_payload(raw_items)
            segments = _segments_from_dicts(items)
        except (ValueError, json.JSONDecodeError, UnpvValidationError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        _sync_timeline_rows(obj, segments)
        p = self._stored_path(obj)
        if p:
            update_unpv_metadata(p, segments)
            with zipfile.ZipFile(p, "r") as zf:
                obj.metadata_xml = zf.read("metadata.xml").decode("utf-8")
            obj.sha256 = sha256_bytes(p.read_bytes())
            obj.archive_size_bytes = os.path.getsize(p)
            obj.save(update_fields=["metadata_xml", "sha256", "archive_size_bytes", "updated_at"])

        publish_event(
            "unpv.timelines_updated",
            "ImaginedSpeechFile",
            obj.id,
            {"name": obj.name, "timelines": len(segments)},
        )
        return Response(self.get_serializer(obj).data)


class TimelineFileViewSet(viewsets.ModelViewSet):
    queryset = TimelineFile.objects.select_related("imagined_speech_file").all()
    serializer_class = TimelineFileSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        file_id = self.request.query_params.get("imagined_speech_file")
        if file_id:
            qs = qs.filter(imagined_speech_file_id=file_id)
        return qs
