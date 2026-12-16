from __future__ import annotations

import datetime as dt
import hashlib
import os
import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional
from xml.etree import ElementTree as ET

# Table 2.1: EEG file formats mapped in the UnespVoice dissertation
SUPPORTED_EEG_FORMATS: dict[str, dict[str, str]] = {
    ".edf": {"label": "EDF", "description": "European Data Format for EEG and bioelectrical signals"},
    ".edf+": {"label": "EDF+", "description": "Extended EDF with additional annotations and events"},
    ".bdf": {"label": "BDF", "description": "BioSemi Data Format (24-bit EDF variant)"},
    ".cdf": {"label": "CDF", "description": "Common Data Format for scientific and EEG data"},
    ".mat": {"label": "MAT", "description": "MATLAB scientific data matrix format"},
    ".txt": {"label": "TXT", "description": "Plain-text delimited EEG signal export"},
    ".csv": {"label": "CSV", "description": "Comma-separated values EEG signal export"},
    ".vhdr": {"label": "VHDR", "description": "BrainVision Header file"},
    ".vmrk": {"label": "VMRK", "description": "BrainVision Marker file"},
    ".eeg": {"label": "EEG", "description": "Raw EEG binary signal file"},
    ".fif": {"label": "FIF", "description": "Neuromag/MNE Functional Image Format"},
    ".set": {"label": "SET", "description": "EEGLAB dataset format"},
    ".gdf": {"label": "GDF", "description": "General Data Format for biosignals"},
}

SUPPORTED_AUDIO_FORMATS: dict[str, str] = {
    ".wav": "Waveform Audio File Format (uncompressed/lossless PCM)",
    ".flac": "Free Lossless Audio Codec",
    ".ogg": "Ogg Vorbis / Opus Audio",
    ".mp3": "MPEG-1 Audio Layer III",
    ".m4a": "MPEG-4 Audio",
    ".aiff": "Audio Interchange File Format",
}

COMPRESSION_ALGORITHMS: dict[str, int] = {
    "deflate": zipfile.ZIP_DEFLATED,
    "lzma": zipfile.ZIP_LZMA,
    "stored": zipfile.ZIP_STORED,
}

METADATA_FILENAME = "metadata.xml"
RAW_EEG_DIR = "raw/eeg"
RAW_AUDIO_DIR = "raw/audio"
_TIME_RE = re.compile(r"^\d{2}:\d{2}(:\d{2}(\.\d{1,3})?)?$")


class UnpvValidationError(ValueError):
    """Raised when a .unpv container or its metadata fails validation."""


@dataclass
class TimeSegment:
    """Represents one audio-EEG alignment interval in the Temporal Track (Trilha Temporal)."""

    start_time: str
    end_time: str
    timeline: str = "Timeline #01"
    track_type: str = "aligned"
    label: str = ""
    audio_label: str = ""
    eeg_label: str = ""
    modality: str = "imagined"
    order: int = 1

    def validate(self) -> None:
        if not self.start_time or not self.end_time:
            raise UnpvValidationError("Each time segment must define start_time and end_time.")
        if not _TIME_RE.match(self.start_time.strip()):
            raise UnpvValidationError(
                f"Invalid start_time '{self.start_time}'. Expected HH:MM:SS or MM:SS (optional .ms)."
            )
        if not _TIME_RE.match(self.end_time.strip()):
            raise UnpvValidationError(
                f"Invalid end_time '{self.end_time}'. Expected HH:MM:SS or MM:SS (optional .ms)."
            )


@dataclass
class RawFileDescriptor:
    """Metadata and integrity hash for an untouched raw signal file inside .unpv."""

    filename: str
    file_format: str
    size_bytes: int
    sha256: str
    device: str = ""


@dataclass
class UnpvMetadata:
    """Structured representation of the .unpv metadata.xml document (Figure 2.4)."""

    name: str
    creation_date: str
    total_size: str
    total_size_bytes: int = 0
    compression: str = "deflate"
    eeg_file: Optional[RawFileDescriptor] = None
    audio_file: Optional[RawFileDescriptor] = None
    times: list[TimeSegment] = field(default_factory=list)


@dataclass
class UnpvPackageInfo:
    """Summary returned when inspecting or validating a .unpv file."""

    metadata: UnpvMetadata
    archive_size_bytes: int
    entries: list[str]
    eeg_entry: Optional[str]
    audio_entry: Optional[str]
    integrity_ok: bool
    warnings: list[str] = field(default_factory=list)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def format_human_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes}B"
    kb = size_bytes / 1024
    if kb < 1024:
        return f"{round(kb, 2):g}KB"
    mb = kb / 1024
    return f"{round(mb, 2):g}MB"


def _safe_filename(name: str) -> str:
    cleaned = Path(name).name.strip()
    if not cleaned or cleaned in {".", ".."}:
        raise UnpvValidationError(f"Unsafe or empty filename: {name!r}")
    return cleaned


def _safe_archive_member(member_name: str) -> str:
    normalized = posixpath.normpath(member_name.replace("\\", "/"))
    if normalized.startswith("/") or normalized.startswith("..") or "/../" in normalized:
        raise UnpvValidationError(f"Unsafe archive entry path detected: {member_name!r}")
    return normalized


def _xml_safe_check(xml_bytes: bytes) -> None:
    upper = xml_bytes[:4096].upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise UnpvValidationError("XML DOCTYPE/ENTITY declarations are forbidden for security.")


def _indent_xml(elem: ET.Element, level: int = 0) -> None:
    indent = "\n" + level * "    "
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = indent + "    "
        for child in elem:
            _indent_xml(child, level + 1)
        if not child.tail or not child.tail.strip():  # type: ignore[undefined-variable]
            child.tail = indent
    elif level and (not elem.tail or not elem.tail.strip()):
        elem.tail = indent


def build_metadata_xml(metadata: UnpvMetadata) -> bytes:
    """Serialize UnpvMetadata into UTF-8 XML matching Figure 2.4 with extended integrity fields."""
    root = ET.Element("file", {"version": "1.0", "format": "unpv"})

    ET.SubElement(root, "name").text = metadata.name
    ET.SubElement(root, "creation_date").text = metadata.creation_date
    ET.SubElement(root, "total_size").text = metadata.total_size
    ET.SubElement(root, "total_size_bytes").text = str(metadata.total_size_bytes)
    ET.SubElement(root, "compression").text = metadata.compression

    if metadata.eeg_file:
        eeg_el = ET.SubElement(root, "eeg_file")
        ET.SubElement(eeg_el, "filename").text = metadata.eeg_file.filename
        ET.SubElement(eeg_el, "format").text = metadata.eeg_file.file_format
        ET.SubElement(eeg_el, "size_bytes").text = str(metadata.eeg_file.size_bytes)
        ET.SubElement(eeg_el, "sha256").text = metadata.eeg_file.sha256
        if metadata.eeg_file.device:
            ET.SubElement(eeg_el, "device").text = metadata.eeg_file.device

    if metadata.audio_file:
        audio_el = ET.SubElement(root, "audio_file")
        ET.SubElement(audio_el, "filename").text = metadata.audio_file.filename
        ET.SubElement(audio_el, "format").text = metadata.audio_file.file_format
        ET.SubElement(audio_el, "size_bytes").text = str(metadata.audio_file.size_bytes)
        ET.SubElement(audio_el, "sha256").text = metadata.audio_file.sha256

    times_el = ET.SubElement(root, "times")
    for idx, seg in enumerate(metadata.times, start=1):
        seg.validate()
        attrs = {
            "timeline": seg.timeline or "Timeline #01",
            "track_type": seg.track_type or "aligned",
            "order": str(seg.order or idx),
        }
        if seg.label:
            attrs["label"] = seg.label
        time_el = ET.SubElement(times_el, "time", attrs)
        ET.SubElement(time_el, "start_time").text = seg.start_time.strip()
        ET.SubElement(time_el, "end_time").text = seg.end_time.strip()
        if seg.audio_label:
            ET.SubElement(time_el, "audio_label").text = seg.audio_label
        if seg.eeg_label:
            ET.SubElement(time_el, "eeg_label").text = seg.eeg_label
        if seg.modality:
            ET.SubElement(time_el, "modality").text = seg.modality

    _indent_xml(root)
    xml_body = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return xml_body + b"\n"


def _text_of(parent: ET.Element, tag: str, default: str = "") -> str:
    child = parent.find(tag)
    if child is None or child.text is None:
        return default
    return child.text.strip()


def parse_metadata_xml(xml_bytes: bytes) -> UnpvMetadata:
    """Parse Figure 2.4 compatible metadata.xml safely into UnpvMetadata."""
    _xml_safe_check(xml_bytes)
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise UnpvValidationError(f"Malformed metadata XML: {exc}") from exc

    if root.tag != "file":
        raise UnpvValidationError(f"Expected <file> root XML tag, got <{root.tag}>.")

    name = _text_of(root, "name")
    creation_date = _text_of(root, "creation_date")
    total_size = _text_of(root, "total_size")
    if not name or not creation_date or not total_size:
        raise UnpvValidationError("metadata.xml must contain <name>, <creation_date>, and <total_size>.")

    total_size_bytes_str = _text_of(root, "total_size_bytes", "0")
    try:
        total_size_bytes = int(total_size_bytes_str)
    except ValueError:
        total_size_bytes = 0

    compression = _text_of(root, "compression", "deflate")

    eeg_file: Optional[RawFileDescriptor] = None
    eeg_el = root.find("eeg_file")
    if eeg_el is not None:
        eeg_file = RawFileDescriptor(
            filename=_text_of(eeg_el, "filename"),
            file_format=_text_of(eeg_el, "format"),
            size_bytes=int(_text_of(eeg_el, "size_bytes", "0") or 0),
            sha256=_text_of(eeg_el, "sha256"),
            device=_text_of(eeg_el, "device"),
        )

    audio_file: Optional[RawFileDescriptor] = None
    audio_el = root.find("audio_file")
    if audio_el is not None:
        audio_file = RawFileDescriptor(
            filename=_text_of(audio_el, "filename"),
            file_format=_text_of(audio_el, "format"),
            size_bytes=int(_text_of(audio_el, "size_bytes", "0") or 0),
            sha256=_text_of(audio_el, "sha256"),
        )

    times: list[TimeSegment] = []
    times_el = root.find("times")
    if times_el is not None:
        for idx, time_el in enumerate(times_el.findall("time"), start=1):
            seg = TimeSegment(
                start_time=_text_of(time_el, "start_time"),
                end_time=_text_of(time_el, "end_time"),
                timeline=time_el.attrib.get("timeline", "Timeline #01"),
                track_type=time_el.attrib.get("track_type", "aligned"),
                label=time_el.attrib.get("label", _text_of(time_el, "label")),
                audio_label=_text_of(time_el, "audio_label"),
                eeg_label=_text_of(time_el, "eeg_label"),
                modality=_text_of(time_el, "modality", "imagined"),
                order=int(time_el.attrib.get("order", str(idx)) or idx),
            )
            seg.validate()
            times.append(seg)

    return UnpvMetadata(
        name=name,
        creation_date=creation_date,
        total_size=total_size,
        total_size_bytes=total_size_bytes,
        compression=compression,
        eeg_file=eeg_file,
        audio_file=audio_file,
        times=times,
    )


def pack_unpv(
    output_path: str | Path,
    eeg_path: str | Path,
    audio_path: str | Path,
    times: Iterable[TimeSegment] = (),
    *,
    package_name: Optional[str] = None,
    creation_date: Optional[str] = None,
    eeg_device: str = "",
    compression: str = "deflate",
) -> UnpvMetadata:
    """Create a lossless .unpv archive from untouched raw EEG and Audio files."""
    if compression not in COMPRESSION_ALGORITHMS:
        raise UnpvValidationError(
            f"Unsupported compression '{compression}'. Choose from {sorted(COMPRESSION_ALGORITHMS)}."
        )

    eeg_file_path = Path(eeg_path)
    audio_file_path = Path(audio_path)
    out_path = Path(output_path)

    if not eeg_file_path.is_file():
        raise UnpvValidationError(f"EEG file not found: {eeg_file_path}")
    if not audio_file_path.is_file():
        raise UnpvValidationError(f"Audio file not found: {audio_file_path}")

    eeg_bytes = eeg_file_path.read_bytes()
    audio_bytes = audio_file_path.read_bytes()

    return pack_unpv_from_bytes(
        output_path=out_path,
        eeg_filename=eeg_file_path.name,
        eeg_bytes=eeg_bytes,
        audio_filename=audio_file_path.name,
        audio_bytes=audio_bytes,
        times=times,
        package_name=package_name or out_path.name,
        creation_date=creation_date,
        eeg_device=eeg_device,
        compression=compression,
    )


def pack_unpv_from_bytes(
    output_path: str | Path,
    eeg_filename: str,
    eeg_bytes: bytes,
    audio_filename: str,
    audio_bytes: bytes,
    times: Iterable[TimeSegment] = (),
    *,
    package_name: Optional[str] = None,
    creation_date: Optional[str] = None,
    eeg_device: str = "",
    compression: str = "deflate",
) -> UnpvMetadata:
    """Create a lossless .unpv archive directly from raw in-memory bytes."""
    if compression not in COMPRESSION_ALGORITHMS:
        raise UnpvValidationError(
            f"Unsupported compression '{compression}'. Choose from {sorted(COMPRESSION_ALGORITHMS)}."
        )

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    safe_eeg = _safe_filename(eeg_filename)
    safe_audio = _safe_filename(audio_filename)
    eeg_ext = Path(safe_eeg).suffix.lower()
    audio_ext = Path(safe_audio).suffix.lower()

    total_raw_bytes = len(eeg_bytes) + len(audio_bytes)
    time_list = list(times)
    for seg in time_list:
        seg.validate()

    pkg_name = package_name or out_path.name
    if not pkg_name.endswith(".unpv"):
        pkg_name = f"{pkg_name}.unpv"

    metadata = UnpvMetadata(
        name=pkg_name,
        creation_date=creation_date or dt.date.today().isoformat(),
        total_size=format_human_size(total_raw_bytes),
        total_size_bytes=total_raw_bytes,
        compression=compression,
        eeg_file=RawFileDescriptor(
            filename=safe_eeg,
            file_format=(eeg_ext.upper() or "UNKNOWN"),
            size_bytes=len(eeg_bytes),
            sha256=sha256_bytes(eeg_bytes),
            device=eeg_device,
        ),
        audio_file=RawFileDescriptor(
            filename=safe_audio,
            file_format=(audio_ext.upper() or "UNKNOWN"),
            size_bytes=len(audio_bytes),
            sha256=sha256_bytes(audio_bytes),
        ),
        times=time_list,
    )
    xml_bytes = build_metadata_xml(metadata)

    zip_method = COMPRESSION_ALGORITHMS[compression]
    with zipfile.ZipFile(out_path, mode="w", compression=zip_method) as zf:
        zf.writestr(METADATA_FILENAME, xml_bytes)
        zf.writestr(f"{RAW_EEG_DIR}/{safe_eeg}", eeg_bytes)
        zf.writestr(f"{RAW_AUDIO_DIR}/{safe_audio}", audio_bytes)

    return metadata


def inspect_unpv(unpv_path: str | Path) -> UnpvPackageInfo:
    """Inspect a .unpv container, parse metadata.xml, and verify lossless SHA-256 hashes."""
    path = Path(unpv_path)
    if not path.is_file():
        raise UnpvValidationError(f".unpv file not found: {path}")

    try:
        zf = zipfile.ZipFile(path, mode="r")
    except zipfile.BadZipFile as exc:
        raise UnpvValidationError(f"Invalid .unpv container (not a valid ZIP archive): {exc}") from exc

    with zf:
        raw_entries = [_safe_archive_member(name) for name in zf.namelist()]
        xml_candidates = [e for e in raw_entries if e == METADATA_FILENAME or e.endswith(".xml") and "/" not in e]
        if not xml_candidates:
            raise UnpvValidationError("Missing metadata.xml inside .unpv container.")
        xml_entry = METADATA_FILENAME if METADATA_FILENAME in xml_candidates else xml_candidates[0]
        metadata = parse_metadata_xml(zf.read(xml_entry))

        eeg_entries = [e for e in raw_entries if e.startswith(f"{RAW_EEG_DIR}/") and not e.endswith("/")]
        audio_entries = [e for e in raw_entries if e.startswith(f"{RAW_AUDIO_DIR}/") and not e.endswith("/")]

        warnings: list[str] = []
        eeg_entry = eeg_entries[0] if eeg_entries else None
        audio_entry = audio_entries[0] if audio_entries else None

        if not eeg_entry:
            warnings.append("No raw EEG file found under raw/eeg/ in archive.")
        if not audio_entry:
            warnings.append("No raw audio file found under raw/audio/ in archive.")

        integrity_ok = True
        if eeg_entry and metadata.eeg_file and metadata.eeg_file.sha256:
            actual_eeg_hash = sha256_bytes(zf.read(eeg_entry))
            if actual_eeg_hash != metadata.eeg_file.sha256:
                integrity_ok = False
                warnings.append("EEG checksum mismatch: file may be corrupted.")

        if audio_entry and metadata.audio_file and metadata.audio_file.sha256:
            actual_audio_hash = sha256_bytes(zf.read(audio_entry))
            if actual_audio_hash != metadata.audio_file.sha256:
                integrity_ok = False
                warnings.append("Audio checksum mismatch: file may be corrupted.")

    return UnpvPackageInfo(
        metadata=metadata,
        archive_size_bytes=os.path.getsize(path),
        entries=raw_entries,
        eeg_entry=eeg_entry,
        audio_entry=audio_entry,
        integrity_ok=integrity_ok,
        warnings=warnings,
    )


def validate_unpv(unpv_path: str | Path) -> UnpvPackageInfo:
    """Strictly validate a .unpv file; raises UnpvValidationError if invalid or corrupted."""
    info = inspect_unpv(unpv_path)
    if not info.integrity_ok:
        raise UnpvValidationError("; ".join(info.warnings) or "SHA-256 integrity verification failed.")
    if not info.eeg_entry or not info.audio_entry:
        raise UnpvValidationError("; ".join(info.warnings) or "Missing raw EEG or audio file.")
    return info


def extract_unpv(unpv_path: str | Path, output_dir: str | Path, *, verify: bool = True) -> dict[str, Path]:
    """Extract metadata.xml and untouched raw EEG & Audio files from a .unpv archive."""
    info = validate_unpv(unpv_path) if verify else inspect_unpv(unpv_path)
    dest = Path(output_dir)
    dest.mkdir(parents=True, exist_ok=True)

    extracted: dict[str, Path] = {}
    with zipfile.ZipFile(unpv_path, mode="r") as zf:
        for member in info.entries:
            if member.endswith("/"):
                continue
            safe_rel = _safe_archive_member(member)
            target = (dest / safe_rel).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise UnpvValidationError(f"Path traversal blocked for {member!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(member))
            if member == METADATA_FILENAME:
                extracted["metadata"] = target
            elif member == info.eeg_entry:
                extracted["eeg"] = target
            elif member == info.audio_entry:
                extracted["audio"] = target
    return extracted


def update_unpv_metadata(unpv_path: str | Path, times: Iterable[TimeSegment]) -> UnpvMetadata:
    """Rewrite metadata.xml inside an existing .unpv archive while preserving raw EEG/Audio bytes untouched."""
    path = Path(unpv_path)
    info = inspect_unpv(path)
    updated_times = list(times)
    for seg in updated_times:
        seg.validate()

    info.metadata.times = updated_times
    new_xml = build_metadata_xml(info.metadata)

    zip_method = COMPRESSION_ALGORITHMS.get(info.metadata.compression, zipfile.ZIP_DEFLATED)
    tmp_path = path.with_suffix(".unpv.tmp")
    with zipfile.ZipFile(path, mode="r") as src, zipfile.ZipFile(tmp_path, mode="w", compression=zip_method) as dst:
        dst.writestr(METADATA_FILENAME, new_xml)
        for member in info.entries:
            if member == METADATA_FILENAME or member.endswith("/"):
                continue
            dst.writestr(member, src.read(member))
    os.replace(tmp_path, path)
    return info.metadata
