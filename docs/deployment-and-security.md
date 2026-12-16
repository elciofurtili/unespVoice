# Deployment, Privacy (LGPD / GDPR) & Git Security

## 1. Preventing Sensitive Files from Reaching Public Git

The root `.gitignore` is configured to block accidental commits of:

- **Secrets & Credentials**: `.env`, `.env.*` (except `.env.example`), `*.pem`, `*.key`, `*.crt`, `*.p12`, `secrets/`, `credentials*.json`.
- **Private & Research Documents**: `*.pdf`, `*.doc`, `*.docx`, `*.xls`, `*.xlsx`, `private/`, `docs/private/`, `data/private/`, `datasets/`.
- **Participant Signal & Audio Data**: `*.unpv`, `*.edf`, `*.edf+`, `*.bdf`, `*.cdf`, `*.mat`, `*.vhdr`, `*.vmrk`, `*.eeg`, `*.fif`, `*.set`, `*.gdf`, `*.wav`, `*.flac`, `*.ogg`, `*.mp3`, `*.m4a`.
- **Runtime Storage & Databases**: `media/`, `backvoice/media/`, `*.sqlite3`, `*.db`, `postgres_data/`, `kafka_data/`.
- **Build & Cache Artifacts**: `__pycache__/`, `*.pyc`, `node_modules/`, `dist/`, `.venv/`, `venv/`.

> Always run `git status` and review `git diff --cached` before pushing to a public repository.

---

## 2. Environment Variables

Copy `.env.example` to `.env` before starting the application:

| Variable | Description | Default |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | Cryptographic secret key (must be rotated in production) | Dev-only fallback |
| `DJANGO_DEBUG` | Enable Django debug mode (`False` in production) | `True` |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames | `localhost,127.0.0.1,0.0.0.0,backvoice` |
| `CORS_ALLOWED_ORIGINS` | Allowed frontend origins for CORS | `http://localhost:5173,...` |
| `DB_ENGINE` | `postgresql` or `sqlite3` | `postgresql` (Compose) / `sqlite3` (local) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL connection parameters | `unespvoice` |
| `KAFKA_ENABLED` | Enable Apache Kafka event streaming (`True`/`False`) | `False` |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka broker address(es) | `kafka:9092` |
| `KAFKA_TOPIC` | Unified queue topic name | `unespvoice.events` |
| `VITE_API_BASE_URL` | API base URL compiled into `frontvoice` | `http://localhost:8000/api` |

---

## 3. Data Protection & Ethics Checklist (LGPD / GDPR)

Before publishing any `.unpv` package on a public unespVoice instance:

1. Remove direct personal identifiers from filenames, XML `<name>`, and `<device>` fields (use anonymized participant IDs such as `S01`, `S02`).
2. Strip any identifying metadata embedded inside `.EDF` patient headers prior to packaging.
3. Ensure Institutional Review Board / Ethics Committee (*CEP*) consent covers open scientific data sharing.
4. Set `is_public=False` for restricted internal datasets.

---

## 4. Production Deployment Notes

- Set `DJANGO_DEBUG=False` and provide a strong random `DJANGO_SECRET_KEY`.
- Place `frontvoice` and `backvoice` behind a TLS-terminating reverse proxy (Nginx, Traefik, or Caddy) with HTTPS enabled.
- Back up the `postgres_data` and `media_data` Docker volumes regularly.
