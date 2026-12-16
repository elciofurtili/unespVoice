import secrets
import uuid
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone


class Org(models.Model):
    """Research institution, laboratory, or organization sharing imagined speech datasets."""

    name = models.CharField(max_length=255)
    email = models.EmailField()
    website = models.CharField(max_length=255, blank=True, default="")
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class User(models.Model):
    """Platform researcher or collaborator linked to an Organization."""

    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    birthdate = models.DateField(null=True, blank=True)
    description = models.CharField(max_length=200, blank=True, default="")
    org = models.ForeignKey(Org, on_delete=models.SET_NULL, null=True, blank=True, related_name="members")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["id"]

    def set_password(self, raw_password: str) -> None:
        self.password = make_password(raw_password)

    def verify_password(self, raw_password: str) -> bool:
        if not self.password:
            return False
        if self.password.startswith(("pbkdf2_", "argon2$", "bcrypt$", "scrypt$")):
            return check_password(raw_password, self.password)
        return self.password == raw_password

    @property
    def is_authenticated(self) -> bool:
        return True

    def __str__(self) -> str:
        return f"{self.name} <{self.email}>"


class UserToken(models.Model):
    """Bearer/Token credential for API & frontend sessions."""

    key = models.CharField(max_length=64, unique=True, db_index=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tokens")
    created_at = models.DateTimeField(default=timezone.now)

    @classmethod
    def issue_for(cls, user: User) -> "UserToken":
        return cls.objects.create(user=user, key=secrets.token_hex(24))

    def __str__(self) -> str:
        return f"Token({self.user_id})"


class OrganizationSolicitation(models.Model):
    """Request from a researcher to join an Organization."""

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="org_solicitations")
    org = models.ForeignKey(Org, on_delete=models.CASCADE, related_name="solicitations")
    message = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user.email} -> {self.org.name} ({self.status})"


class Project(models.Model):
    """Imagined Speech research project or published study linked to .unpv files."""

    STATUS_ACTIVE = "active"
    STATUS_INACTIVE = "inactive"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_INACTIVE, "Inactive"),
    ]

    title = models.CharField(max_length=255)
    resume = models.CharField(max_length=255)
    article = models.TextField(blank=True, default="")
    authors = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    attachment = models.FileField(upload_to="project_attachments/", null=True, blank=True)
    org = models.ForeignKey(Org, on_delete=models.SET_NULL, null=True, blank=True, related_name="projects")
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="projects")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class ImaginedSpeechFile(models.Model):
    """
    Corresponds to `imaginedspeech_file` in Figure 3.5.
    Stores a lossless `.unpv` package (raw EEG + raw Audio + metadata.xml).
    """

    file_code = models.CharField(max_length=36, unique=True, default=uuid.uuid4)
    name = models.CharField(max_length=255)
    creation_date = models.DateField(default=timezone.localdate)
    total_size = models.CharField(max_length=64, default="0B")
    total_size_bytes = models.BigIntegerField(default=0)
    archive_size_bytes = models.BigIntegerField(default=0)
    unpv_file = models.FileField(upload_to="unpv_packages/", null=True, blank=True)
    path = models.CharField(max_length=512, blank=True, default="")
    eeg_filename = models.CharField(max_length=255, blank=True, default="")
    eeg_format = models.CharField(max_length=32, blank=True, default="")
    eeg_device = models.CharField(max_length=128, blank=True, default="")
    audio_filename = models.CharField(max_length=255, blank=True, default="")
    audio_format = models.CharField(max_length=32, blank=True, default="")
    compression = models.CharField(max_length=32, default="deflate")
    sha256 = models.CharField(max_length=64, blank=True, default="")
    metadata_xml = models.TextField(blank=True, default="")
    is_public = models.BooleanField(default=True)
    project = models.ForeignKey(
        Project, on_delete=models.SET_NULL, null=True, blank=True, related_name="imagined_speech_files"
    )
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="imagined_speech_files"
    )
    org = models.ForeignKey(
        Org, on_delete=models.SET_NULL, null=True, blank=True, related_name="imagined_speech_files"
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name


class TimelineFile(models.Model):
    """
    Corresponds to `timeline_file` in Figure 3.5 and the Temporal Track (Trilha Temporal)
    in Figures 2.5 and 3.8.
    """

    TRACK_ALIGNED = "aligned"
    TRACK_AUDIO = "audio"
    TRACK_EEG = "eeg"
    TRACK_CHOICES = [
        (TRACK_ALIGNED, "Aligned"),
        (TRACK_AUDIO, "Audio"),
        (TRACK_EEG, "EEG"),
    ]

    MODALITY_IMAGINED = "imagined"
    MODALITY_SPOKEN = "spoken"
    MODALITY_CHOICES = [
        (MODALITY_IMAGINED, "Imagined"),
        (MODALITY_SPOKEN, "Spoken"),
    ]

    imagined_speech_file = models.ForeignKey(
        ImaginedSpeechFile, on_delete=models.CASCADE, related_name="timelines"
    )
    timeline_name = models.CharField(max_length=64, default="Timeline #01")
    track_type = models.CharField(max_length=16, choices=TRACK_CHOICES, default=TRACK_ALIGNED)
    label = models.CharField(max_length=255, blank=True, default="")
    audio_label = models.CharField(max_length=64, blank=True, default="AUDIO 01")
    eeg_label = models.CharField(max_length=64, blank=True, default="EEG 01")
    modality = models.CharField(max_length=16, choices=MODALITY_CHOICES, default=MODALITY_IMAGINED)
    start_time = models.CharField(max_length=32)
    end_time = models.CharField(max_length=32)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["timeline_name", "order", "id"]

    def __str__(self) -> str:
        return f"{self.timeline_name}: {self.start_time}-{self.end_time}"


class SyncEventLog(models.Model):
    """Records unified queue / Apache Kafka streaming events for observability and inter-org sync."""

    topic = models.CharField(max_length=128, default="unespvoice.events")
    event_type = models.CharField(max_length=64)
    entity = models.CharField(max_length=64)
    entity_id = models.CharField(max_length=64)
    status = models.CharField(max_length=32, default="recorded")
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"[{self.status}] {self.event_type} ({self.entity}:{self.entity_id})"
