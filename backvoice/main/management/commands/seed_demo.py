"""Seed synthetic sample organizations, researchers, projects, and .unpv packages."""

from __future__ import annotations

import uuid
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from main.models import ImaginedSpeechFile, Org, Project, TimelineFile, User
from unpv import TimeSegment, pack_unpv_from_bytes
from unpv.spec import sha256_bytes


class Command(BaseCommand):
    help = "Populate synthetic sample data (no real participant data) for local testing."

    def handle(self, *args, **options):
        org, _ = Org.objects.get_or_create(
            name="UNESP Speech & BCI Lab",
            defaults={
                "email": "lab@unespvoice.org",
                "website": "https://github.com/elciofurtili/unespVoice",
                "description": "Open research group for Imagined Speech and Brain-Computer Interfaces.",
            },
        )

        user, created = User.objects.get_or_create(
            email="researcher@unespvoice.org",
            defaults={
                "name": "Demo Researcher",
                "description": "BCI & Imagined Speech researcher",
                "org": org,
            },
        )
        if created:
            user.set_password("UnespVoice!2024")
            user.save()

        project, _ = Project.objects.get_or_create(
            title="Portuguese Imagined Vowels Benchmark (Synthetic)",
            defaults={
                "resume": "Synthetic baseline dataset pairing spoken audio and raw EEG channels.",
                "article": (
                    "This synthetic sample project demonstrates the .unpv lossless package format "
                    "with synchronized Temporal Track (Trilha Temporal) intervals."
                ),
                "authors": "Furtili Junior, E. L.; Guido, R. C.",
                "status": Project.STATUS_ACTIVE,
                "org": org,
                "user": user,
            },
        )

        if not ImaginedSpeechFile.objects.filter(project=project).exists():
            file_code = str(uuid.uuid4())
            pkg_name = "synthetic_vowels_s01.unpv"
            rel_path = f"unpv_packages/{file_code}_{pkg_name}"
            dest = Path(settings.MEDIA_ROOT) / rel_path
            eeg_bytes = b"0       SYNTHETIC_EDF_HEADER_RAW_EEG_SIGNAL_SAMPLES" * 64
            audio_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt SYNTHETIC_PCM_AUDIO" * 48
            segments = [
                TimeSegment("00:00:02", "00:00:05", "Timeline #01", "aligned", "vogal_a", "AUDIO 01", "EEG 01", "spoken", 1),
                TimeSegment("00:00:12", "00:00:23", "Timeline #01", "aligned", "vogal_a", "AUDIO 02", "EEG 02", "imagined", 2),
                TimeSegment("00:00:34", "00:00:38", "Timeline #02", "aligned", "vogal_e", "AUDIO 03", "EEG 03", "imagined", 3),
            ]
            meta = pack_unpv_from_bytes(
                output_path=dest,
                eeg_filename="s01_vowels.edf",
                eeg_bytes=eeg_bytes,
                audio_filename="s01_vowels.wav",
                audio_bytes=audio_bytes,
                times=segments,
                package_name=pkg_name,
                eeg_device="Neurosoft",
                compression="deflate",
            )
            import zipfile

            with zipfile.ZipFile(dest, "r") as zf:
                xml_text = zf.read("metadata.xml").decode("utf-8")

            speech_file = ImaginedSpeechFile.objects.create(
                file_code=file_code,
                name=meta.name,
                total_size=meta.total_size,
                total_size_bytes=meta.total_size_bytes,
                archive_size_bytes=dest.stat().st_size,
                unpv_file=rel_path,
                path=rel_path,
                eeg_filename="s01_vowels.edf",
                eeg_format=".EDF",
                eeg_device="Neurosoft",
                audio_filename="s01_vowels.wav",
                audio_format=".WAV",
                compression="deflate",
                sha256=sha256_bytes(dest.read_bytes()),
                metadata_xml=xml_text,
                is_public=True,
                project=project,
                user=user,
                org=org,
            )
            TimelineFile.objects.bulk_create(
                [
                    TimelineFile(
                        imagined_speech_file=speech_file,
                        timeline_name=s.timeline,
                        track_type=s.track_type,
                        label=s.label,
                        audio_label=s.audio_label,
                        eeg_label=s.eeg_label,
                        modality=s.modality,
                        start_time=s.start_time,
                        end_time=s.end_time,
                        order=s.order,
                    )
                    for s in segments
                ]
            )

        self.stdout.write(self.style.SUCCESS("Synthetic demo seed complete."))
