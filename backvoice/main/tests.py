import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from unpv import (
    TimeSegment,
    UnpvValidationError,
    extract_unpv,
    pack_unpv,
    pack_unpv_from_bytes,
    parse_metadata_xml,
    validate_unpv,
)


class UnpvSpecificationTests(APITestCase):
    def test_lossless_roundtrip_and_checksum(self):
        raw_eeg = bytes(range(256)) * 20
        raw_audio = b"RIFF_SYNTHETIC_AUDIO_" * 150
        segments = [
            TimeSegment("00:00:02", "00:00:05", timeline="Timeline #01", label="sim", audio_label="AUDIO 01", eeg_label="EEG 01"),
            TimeSegment("00:00:12", "00:00:23", timeline="Timeline #01", label="nao", audio_label="AUDIO 02", eeg_label="EEG 02"),
        ]
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            out_unpv = tmp / "trial01.unpv"
            meta = pack_unpv_from_bytes(
                output_path=out_unpv,
                eeg_filename="trial01.edf",
                eeg_bytes=raw_eeg,
                audio_filename="trial01.wav",
                audio_bytes=raw_audio,
                times=segments,
                eeg_device="Emsa TIEEG",
                compression="deflate",
            )
            self.assertEqual(meta.name, "trial01.unpv")
            info = validate_unpv(out_unpv)
            self.assertTrue(info.integrity_ok)
            self.assertEqual(len(info.metadata.times), 2)

            extracted = extract_unpv(out_unpv, tmp / "extracted")
            self.assertEqual(extracted["eeg"].read_bytes(), raw_eeg)
            self.assertEqual(extracted["audio"].read_bytes(), raw_audio)

    def test_figure_2_4_xml_compatibility_and_xxe_rejection(self):
        fig24_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <file>
            <name>example_data.xml</name>
            <creation_date>2024-09-16</creation_date>
            <total_size>1024KB</total_size>
            <times>
                <time>
                    <start_time>08:00:00</start_time>
                    <end_time>12:00:00</end_time>
                </time>
            </times>
        </file>"""
        parsed = parse_metadata_xml(fig24_xml)
        self.assertEqual(parsed.name, "example_data.xml")
        self.assertEqual(parsed.times[0].start_time, "08:00:00")

        malicious_xml = b"""<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><file/>"""
        with self.assertRaises(UnpvValidationError):
            parse_metadata_xml(malicious_xml)

    def test_corrupted_raw_payload_fails_validation(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            eeg = tmp / "s.bdf"
            audio = tmp / "s.wav"
            eeg.write_bytes(b"ORIGINAL_EEG" * 10)
            audio.write_bytes(b"ORIGINAL_AUDIO" * 10)
            pkg = tmp / "pkg.unpv"
            pack_unpv(pkg, eeg, audio, [TimeSegment("00:00:01", "00:00:03")])

            tampered = tmp / "tampered.unpv"
            with zipfile.ZipFile(pkg, "r") as src, zipfile.ZipFile(tampered, "w") as dst:
                for item in src.infolist():
                    data = src.read(item.filename)
                    if item.filename == "raw/eeg/s.bdf":
                        data = b"MODIFIED_EEG" * 10
                    dst.writestr(item, data)

            with self.assertRaises(UnpvValidationError):
                validate_unpv(tampered)


class UnespVoiceApiTests(APITestCase):
    def setUp(self):
        self.temp_media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=Path(self.temp_media))
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def test_full_research_workflow(self):
        # 1. Health check
        health = self.client.get("/api/health/")
        self.assertEqual(health.status_code, status.HTTP_200_OK)
        self.assertEqual(health.data["status"], "ok")

        # 2. Create organization & register researcher
        org_res = self.client.post(
            "/api/orgs/",
            {"name": "UNESP Lab", "email": "lab@unesp.br", "website": "https://unesp.br"},
            format="json",
        )
        self.assertEqual(org_res.status_code, status.HTTP_201_CREATED)
        org_id = org_res.data["id"]

        reg_res = self.client.post(
            "/api/auth/register/",
            {"name": "Elcio", "email": "elcio@unesp.br", "password": "StrongPassword!1", "org": org_id},
            format="json",
        )
        self.assertEqual(reg_res.status_code, status.HTTP_201_CREATED)
        token = reg_res.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

        # 3. Create project
        proj_res = self.client.post(
            "/api/projects/",
            {
                "title": "Imagined Words Study",
                "resume": "Testing 10 Portuguese commands",
                "article": "Full study protocol description.",
                "authors": "Furtili Junior",
                "status": "active",
            },
            format="json",
        )
        self.assertEqual(proj_res.status_code, status.HTTP_201_CREATED)
        project_id = proj_res.data["id"]

        # 4. Pack raw EEG + Audio into .unpv via API
        raw_eeg = b"EDF_HEADER_RAW_EEG_SIGNALS_" * 40
        raw_audio = b"RIFF_WAVE_RAW_AUDIO_DATA_" * 40
        timelines = json.dumps(
            [
                {
                    "timeline_name": "Timeline #01",
                    "track_type": "aligned",
                    "label": "agua",
                    "audio_label": "AUDIO 01",
                    "eeg_label": "EEG 01",
                    "modality": "imagined",
                    "start_time": "00:00:02",
                    "end_time": "00:00:05",
                    "order": 1,
                }
            ]
        )
        pack_res = self.client.post(
            "/api/imagined-speech-files/pack/",
            {
                "name": "session_01",
                "project": project_id,
                "eeg_device": "Neurosoft",
                "timelines": timelines,
                "eeg_file": SimpleUploadedFile("session_01.edf", raw_eeg),
                "audio_file": SimpleUploadedFile("session_01.wav", raw_audio),
            },
            format="multipart",
        )
        self.assertEqual(pack_res.status_code, status.HTTP_201_CREATED, pack_res.data)
        file_id = pack_res.data["id"]
        self.assertEqual(pack_res.data["eeg_format"], ".EDF")
        self.assertEqual(len(pack_res.data["timelines"]), 1)

        # 5. Inspect & verify lossless raw extraction via API
        inspect_res = self.client.get(f"/api/imagined-speech-files/{file_id}/inspect/")
        self.assertEqual(inspect_res.status_code, status.HTTP_200_OK)
        self.assertTrue(inspect_res.data["integrity_ok"])

        eeg_dl = self.client.get(f"/api/imagined-speech-files/{file_id}/raw/eeg/")
        self.assertEqual(eeg_dl.status_code, status.HTTP_200_OK)
        self.assertEqual(eeg_dl.content, raw_eeg)

        audio_dl = self.client.get(f"/api/imagined-speech-files/{file_id}/raw/audio/")
        self.assertEqual(audio_dl.status_code, status.HTTP_200_OK)
        self.assertEqual(audio_dl.content, raw_audio)

        # 6. Update timelines and confirm metadata.xml updates while raw files stay lossless
        tl_res = self.client.put(
            f"/api/imagined-speech-files/{file_id}/timelines/",
            {
                "timelines": [
                    {
                        "timeline_name": "Timeline #01",
                        "label": "agua",
                        "audio_label": "AUDIO 01",
                        "eeg_label": "EEG 01",
                        "start_time": "00:00:02",
                        "end_time": "00:00:05",
                    },
                    {
                        "timeline_name": "Timeline #02",
                        "label": "fogo",
                        "audio_label": "AUDIO 02",
                        "eeg_label": "EEG 02",
                        "start_time": "00:00:17",
                        "end_time": "00:00:26",
                    },
                ]
            },
            format="json",
        )
        self.assertEqual(tl_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(tl_res.data["timelines"]), 2)
        self.assertIn("00:00:17", tl_res.data["metadata_xml"])

        # 7. Download .unpv and re-upload it as a second package
        unpv_dl = self.client.get(f"/api/imagined-speech-files/{file_id}/download/")
        self.assertEqual(unpv_dl.status_code, status.HTTP_200_OK)
        reupload = self.client.post(
            "/api/imagined-speech-files/upload-unpv/",
            {"project": project_id, "unpv_file": SimpleUploadedFile("copy.unpv", unpv_dl.content)},
            format="multipart",
        )
        self.assertEqual(reupload.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(reupload.data["timelines"]), 2)

        # 8. Public dataset manifest & dashboard stats
        export_res = self.client.get("/api/datasets/export/")
        self.assertEqual(export_res.status_code, status.HTTP_200_OK)
        self.assertEqual(export_res.data["count"], 2)

        stats_res = self.client.get("/api/dashboard/stats/")
        self.assertEqual(stats_res.status_code, status.HTTP_200_OK)
        self.assertEqual(stats_res.data["total_projects"], 1)
        self.assertEqual(stats_res.data["total_imagined_speech_files"], 2)
