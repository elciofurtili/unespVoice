"""
unpv — Open-source lossless container format for Imagined Speech research.

Implements the `.unpv` specification described in:
"UnespVoice: Desenvolvimento de uma Plataforma para Armazenamento e
Gerenciamento de Dados em Pesquisas com Sinais de Fala Imaginada"
(Elcio Luciano Furtili Junior, UNESP, 2024).
"""

from .spec import (
    COMPRESSION_ALGORITHMS,
    SUPPORTED_AUDIO_FORMATS,
    SUPPORTED_EEG_FORMATS,
    TimeSegment,
    UnpvMetadata,
    UnpvPackageInfo,
    UnpvValidationError,
    build_metadata_xml,
    extract_unpv,
    inspect_unpv,
    pack_unpv,
    pack_unpv_from_bytes,
    parse_metadata_xml,
    update_unpv_metadata,
    validate_unpv,
)

__all__ = [
    "COMPRESSION_ALGORITHMS",
    "SUPPORTED_AUDIO_FORMATS",
    "SUPPORTED_EEG_FORMATS",
    "TimeSegment",
    "UnpvMetadata",
    "UnpvPackageInfo",
    "UnpvValidationError",
    "build_metadata_xml",
    "extract_unpv",
    "inspect_unpv",
    "pack_unpv",
    "pack_unpv_from_bytes",
    "parse_metadata_xml",
    "update_unpv_metadata",
    "validate_unpv",
]
