"""Command-line tool for creating, inspecting, validating, and extracting .unpv packages."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .spec import (
    TimeSegment,
    UnpvValidationError,
    extract_unpv,
    inspect_unpv,
    pack_unpv,
    validate_unpv,
)


def _parse_segment(raw: str, index: int) -> TimeSegment:
    """Parse 'start-end' or 'start-end:label' into a TimeSegment."""
    label = ""
    if "|" in raw:
        times_part, label = raw.split("|", 1)
    else:
        times_part = raw
    if "-" not in times_part:
        raise argparse.ArgumentTypeError(f"Invalid --time value {raw!r}. Use START-END or START-END|LABEL.")
    start, end = times_part.split("-", 1)
    return TimeSegment(start_time=start.strip(), end_time=end.strip(), label=label.strip(), order=index)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="unpv", description="unespVoice .unpv lossless package CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    pack_p = sub.add_parser("pack", help="Pack raw EEG + raw Audio + timestamps into a .unpv file")
    pack_p.add_argument("--eeg", required=True, help="Path to raw EEG file (.edf, .bdf, .mat, .csv, etc.)")
    pack_p.add_argument("--audio", required=True, help="Path to raw audio file (.wav, .flac, etc.)")
    pack_p.add_argument("--output", "-o", required=True, help="Output .unpv file path")
    pack_p.add_argument("--device", default="", help="EEG device model/brand (optional)")
    pack_p.add_argument("--compression", choices=["deflate", "lzma", "stored"], default="deflate")
    pack_p.add_argument(
        "--time",
        action="append",
        default=[],
        help="Time segment START-END or START-END|LABEL (e.g. 00:00:02-00:00:05|water). Repeatable.",
    )

    inspect_p = sub.add_parser("inspect", help="Inspect a .unpv file and print JSON summary")
    inspect_p.add_argument("file", help="Path to .unpv file")

    validate_p = sub.add_parser("validate", help="Strictly validate a .unpv file and its SHA-256 hashes")
    validate_p.add_argument("file", help="Path to .unpv file")

    extract_p = sub.add_parser("extract", help="Extract raw EEG, Audio, and metadata.xml from a .unpv file")
    extract_p.add_argument("file", help="Path to .unpv file")
    extract_p.add_argument("--output", "-o", required=True, help="Destination directory")

    args = parser.parse_args(argv)

    try:
        if args.command == "pack":
            segments = [_parse_segment(raw, i) for i, raw in enumerate(args.time, start=1)]
            meta = pack_unpv(
                output_path=args.output,
                eeg_path=args.eeg,
                audio_path=args.audio,
                times=segments,
                eeg_device=args.device,
                compression=args.compression,
            )
            print(f"Created {args.output} ({meta.total_size} raw, {len(meta.times)} time segments)")
            return 0

        if args.command == "inspect":
            info = inspect_unpv(args.file)
            payload = {
                "name": info.metadata.name,
                "creation_date": info.metadata.creation_date,
                "total_size": info.metadata.total_size,
                "total_size_bytes": info.metadata.total_size_bytes,
                "archive_size_bytes": info.archive_size_bytes,
                "compression": info.metadata.compression,
                "integrity_ok": info.integrity_ok,
                "eeg_file": info.metadata.eeg_file.__dict__ if info.metadata.eeg_file else None,
                "audio_file": info.metadata.audio_file.__dict__ if info.metadata.audio_file else None,
                "times": [seg.__dict__ for seg in info.metadata.times],
                "warnings": info.warnings,
            }
            print(json.dumps(payload, indent=2))
            return 0

        if args.command == "validate":
            info = validate_unpv(args.file)
            print(f"VALID: {Path(args.file).name} (SHA-256 verified, {len(info.metadata.times)} time segments)")
            return 0

        if args.command == "extract":
            out = extract_unpv(args.file, args.output)
            for key, path in out.items():
                print(f"{key}: {path}")
            return 0
    except UnpvValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
