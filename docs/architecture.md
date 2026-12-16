# System Architecture

unespVoice follows a decoupled, container-ready architecture designed for research laboratories and third-party AI/ML integrations.

## High-Level Component Architecture

```mermaid
flowchart LR
    UI["frontvoice (Vue 3 + Vuestic UI)"] -->|HTTPS / REST JSON + Multipart| API["backvoice (Django 5 + DRF)"]
    EXT["External AI/ML Pipelines"] -->|GET /api/datasets/export/| API
    API -->|ORM / ACID| DB[("PostgreSQL")]
    API -->|Lossless Pack/Validate| FS[(".unpv Media Storage")]
    API -->|Unified Topic Events| KAFKA["Apache Kafka (Optional)"]
    KAFKA --> WORKER["Kafka Consumer Worker"]
    WORKER --> DB
```

### Core Design Principles

1. **Decoupled Front-end and Back-end**: `frontvoice` communicates exclusively through documented REST endpoints (`VITE_API_BASE_URL`), enabling institutions to customize or replace the UI or consume the API directly from Python/MATLAB pipelines.
2. **Raw Data Preservation**: Uploaded EEG and audio signals are stored bit-for-bit inside `.unpv` lossless archives without preprocessing, filtering, or lossy re-encoding.
3. **Unified Event Queue (Apache Kafka)**: When `KAFKA_ENABLED=True`, domain events (`user.registered`, `project.created`, `unpv.packed`, `unpv.uploaded`, `unpv.timelines_updated`, `org.created`, `org.solicitation.*`) are published to a single unified topic (`unespvoice.events`) and mirrored in `SyncEventLog`.

---

## Relational Database Schema

The relational model follows the entity structure defined in the dissertation (Organizations, Researchers, Projects, Imagined Speech `.unpv` Files, and Temporal Track Timelines):

```mermaid
erDiagram
    ORG ||--o{ USER : "has members"
    ORG ||--o{ PROJECT : "owns"
    ORG ||--o{ IMAGINED_SPEECH_FILE : "hosts"
    ORG ||--o{ ORGANIZATION_SOLICITATION : "receives"
    USER ||--o{ ORGANIZATION_SOLICITATION : "submits"
    USER ||--o{ PROJECT : "authors"
    USER ||--o{ IMAGINED_SPEECH_FILE : "uploads"
    PROJECT ||--o{ IMAGINED_SPEECH_FILE : "groups"
    IMAGINED_SPEECH_FILE ||--o{ TIMELINE_FILE : "aligns"

    ORG {
        int id PK
        string name
        string email
        string website
    }
    USER {
        int id PK
        string name
        string email UK
        string password
        date birthdate
        int org_id FK
    }
    PROJECT {
        int id PK
        string title
        string resume
        text article
        string authors
        string status
        int org_id FK
        int user_id FK
    }
    IMAGINED_SPEECH_FILE {
        int id PK
        string file_code UK
        string name
        date creation_date
        string total_size
        bigint total_size_bytes
        string eeg_filename
        string eeg_format
        string audio_filename
        string compression
        string sha256
        text metadata_xml
        int project_id FK
    }
    TIMELINE_FILE {
        int id PK
        int imagined_speech_file_id FK
        string timeline_name
        string track_type
        string label
        string audio_label
        string eeg_label
        string modality
        string start_time
        string end_time
        int order
    }
```
