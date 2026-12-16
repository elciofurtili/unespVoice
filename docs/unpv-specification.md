# `.unpv` File Format Specification

The `.unpv` format is the standardized, lossless container created for **unespVoice** to store raw Brain-Computer Interface (EEG) recordings, raw speech audio recordings, and their synchronized Temporal Track (*Trilha Temporal*) metadata together in a portable, verifiable package.

---

## 1. Container Structure

A `.unpv` file is a standard ZIP archive using **lossless compression** (`deflate`, `lzma`, or `stored`):

```text
example_session.unpv
├── metadata.xml
└── raw/
    ├── eeg/
    │   └── subject01_session01.edf
    └── audio/
        └── subject01_session01.wav
```

### Design Guarantees

- **Zero Signal Mutation**: Raw EEG and Audio files are copied byte-for-byte without resampling, filtering, or lossy re-encoding.
- **Bit-Exact Verification**: `metadata.xml` stores the `sha256` digest and `size_bytes` of both raw payloads. Extraction and validation fail if any byte is altered.
- **Path-Traversal & XXE Protection**: Archive entries are sanitized against zip-slip paths (`..`, leading `/`), and XML parsing rejects `<!DOCTYPE` and `<!ENTITY` declarations.

---

## 2. Supported Formats

### EEG Signal Formats (Table 2.1)

| Extension | Description |
| :--- | :--- |
| `.EDF` | European Data Format for EEG and bioelectrical signals |
| `.EDF+` | Extended EDF with annotations and event markers |
| `.BDF` | BioSemi Data Format (24-bit EDF variant) |
| `.CDF` | Common Data Format for scientific and EEG data |
| `.MAT` | MATLAB data matrices containing EEG channels |
| `.TXT` / `.CSV` | Delimited plain-text EEG signal exports |
| `.VHDR` / `.VMRK` / `.EEG` | BrainVision formats |
| `.FIF` / `.SET` / `.GDF` | MNE/Neuromag, EEGLAB, and General Data Format |

### Audio Formats

`.WAV` (recommended uncompressed PCM), `.FLAC` (lossless), `.OGG`, `.MP3`, `.M4A`, `.AIFF`.

---

## 3. `metadata.xml` Schema

`metadata.xml` preserves backward compatibility with the core schema defined in the dissertation (`<file>`, `<name>`, `<creation_date>`, `<total_size>`, `<times><time><start_time>`, `<end_time>`) while adding optional integrity and track attributes:

```xml
<?xml version="1.0" encoding="utf-8"?>
<file version="1.0" format="unpv">
    <name>synthetic_vowels_s01.unpv</name>
    <creation_date>2026-12-16</creation_date>
    <total_size>4.56KB</total_size>
    <total_size_bytes>4672</total_size_bytes>
    <compression>deflate</compression>
    <eeg_file>
        <filename>s01_vowels.edf</filename>
        <format>.EDF</format>
        <size_bytes>3136</size_bytes>
        <sha256>...</sha256>
        <device>Neurosoft</device>
    </eeg_file>
    <audio_file>
        <filename>s01_vowels.wav</filename>
        <format>.WAV</format>
        <size_bytes>1536</size_bytes>
        <sha256>...</sha256>
    </audio_file>
    <times>
        <time timeline="Timeline #01" track_type="aligned" order="1" label="vogal_a">
            <start_time>00:00:02</start_time>
            <end_time>00:00:05</end_time>
            <audio_label>AUDIO 01</audio_label>
            <eeg_label>EEG 01</eeg_label>
            <modality>spoken</modality>
        </time>
    </times>
</file>
```

Timestamps accept `MM:SS`, `HH:MM:SS`, or `HH:MM:SS.mmm`.

---

## 4. Python SDK & CLI Usage (`backvoice/unpv`)

### CLI

Run from `backvoice/`:

```bash
# Pack raw EEG + Audio into a .unpv container
python -m unpv pack \
  --eeg path/to/trial01.edf \
  --audio path/to/trial01.wav \
  --device "Neurosoft" \
  --time "00:00:02-00:00:05|agua" \
  --time "00:00:12-00:00:23|fogo" \
  --output trial01.unpv

# Inspect metadata and SHA-256 status as JSON
python -m unpv inspect trial01.unpv

# Strictly validate container integrity
python -m unpv validate trial01.unpv

# Extract untouched raw files and metadata.xml
python -m unpv extract trial01.unpv --output ./extracted_trial01
```

### Python API

```python
from unpv import TimeSegment, pack_unpv, validate_unpv, extract_unpv

pack_unpv(
    output_path="trial01.unpv",
    eeg_path="trial01.edf",
    audio_path="trial01.wav",
    times=[TimeSegment("00:00:02", "00:00:05", label="agua", modality="imagined")],
    eeg_device="Neurosoft",
    compression="deflate",
)

info = validate_unpv("trial01.unpv")
print(info.integrity_ok, info.metadata.total_size)

files = extract_unpv("trial01.unpv", "./output")
```
