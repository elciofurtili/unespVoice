# REST API Reference

Base URL (local development / Docker): `http://localhost:8000/api`
Interactive OpenAPI / Swagger UI: `http://localhost:8000/api/docs/`
OpenAPI Schema (YAML/JSON): `http://localhost:8000/api/schema/`

---

## Authentication

Token authentication uses the `Authorization` header:

```text
Authorization: Token <your_token>
```

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/auth/register/` | Register a researcher (`name`, `email`, `password`, optional `org`) |
| `POST` | `/api/auth/login/` | Authenticate with `email` and `password`, returns `token` + `user` |
| `GET` / `PATCH` | `/api/auth/me/` | Fetch or update the authenticated researcher profile |
| `POST` | `/api/auth/logout/` | Revoke the current token |

---

## Core Resources

### Health & Dashboard
- `GET /api/health/` — Database status, Kafka flag, supported EEG/Audio formats.
- `GET /api/dashboard/stats/` — Aggregated counts, compression ratio, EEG format breakdown, recent queue events.

### Organizations & Solicitations
- `GET, POST /api/orgs/` — List or create organizations (`?mine=true`, `?search=...`).
- `GET, PUT, PATCH, DELETE /api/orgs/{id}/` — Manage an organization.
- `GET, POST /api/org-solicitations/` — List or submit membership requests (`?status=pending`, `?org=<id>`).
- `POST /api/org-solicitations/{id}/approve/` — Approve membership request and assign user to org.
- `POST /api/org-solicitations/{id}/reject/` — Reject membership request.

### Projects
- `GET, POST /api/projects/` — List or create research projects (`?mine=true`, `?status=active|inactive`, `?search=...`, `?org=<id>`). Supports multipart upload for `attachment`.
- `GET, PUT, PATCH, DELETE /api/projects/{id}/` — Retrieve, update, or delete a project.

### Imagined Speech (`.unpv`) Packages
- `GET /api/imagined-speech-files/` — List `.unpv` packages (`?mine=true`, `?project=<id>`, `?org=<id>`, `?eeg_format=.EDF`, `?search=...`).
- `POST /api/imagined-speech-files/pack/` — Multipart upload (`eeg_file`, `audio_file`, optional `name`, `project`, `org`, `eeg_device`, `compression`, `timelines` JSON) to create a lossless `.unpv` package.
- `POST /api/imagined-speech-files/upload-unpv/` — Multipart upload (`unpv_file`, optional `project`) to validate and register an existing `.unpv` file.
- `GET /api/imagined-speech-files/{id}/inspect/` — Inspect `.unpv` contents, parsed `metadata.xml`, and live SHA-256 verification.
- `GET /api/imagined-speech-files/{id}/download/` — Download the `.unpv` package.
- `GET /api/imagined-speech-files/{id}/metadata-xml/` — Download `metadata.xml`.
- `GET /api/imagined-speech-files/{id}/raw/eeg/` — Extract and stream the untouched raw EEG file.
- `GET /api/imagined-speech-files/{id}/raw/audio/` — Extract and stream the untouched raw Audio file.
- `PUT, POST /api/imagined-speech-files/{id}/timelines/` — Replace Temporal Track segments and automatically update `metadata.xml` inside the `.unpv` archive.

### External AI / ML Dataset Manifest
- `GET /api/datasets/export/` — Machine-readable JSON manifest of public `.unpv` packages with direct download URLs (`?project=`, `?org=`, `?eeg_format=`, `?search=`).
