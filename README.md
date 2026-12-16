# unespVoice

**Open-source platform for storing, organizing, and sharing Imagined Speech (*Fala Imaginada*) research datasets using the lossless `.unpv` container format.**

unespVoice is based on the master's dissertation *"UnespVoice: Desenvolvimento de uma Plataforma para Armazenamento e Gerenciamento de Dados em Pesquisas com Sinais de Fala Imaginada"* (Elcio Luciano Furtili Junior, UNESP — São José do Rio Preto, 2024). It enables research groups and AI/ML practitioners to bundle **untouched raw EEG recordings**, **untouched raw spoken/reference audio**, and **synchronized Temporal Track (`metadata.xml`) intervals** into standardized `.unpv` packages ready for cross-institutional reuse.

---

## Key Features

- **Lossless `.unpv` File Format (`backvoice/unpv/`)**: Bundles raw EEG signals (`.EDF`, `.EDF+`, `.BDF`, `.CDF`, `.MAT`, `.TXT`, `.CSV`, `.VHDR`, `.FIF`, `.SET`, `.GDF`) and raw audio (`.WAV`, `.FLAC`, `.OGG`, etc.) without altering signal bytes, protected by SHA-256 checksums and lossless compression (`deflate`, `lzma`, or `stored`).
- **Temporal Track (*Trilha Temporal*) Management**: Links audio segments (`AUDIO 01`, ...) and EEG intervals (`EEG 01`, ...) via `<times>` blocks in `metadata.xml`, editable directly in the web UI or via REST API.
- **Modular REST Backend (`backvoice/`)**: Built with Django 5, Django REST Framework, PostgreSQL (with SQLite mode for lightweight tests), OpenAPI/Swagger documentation (`/api/docs/`), and an optional unified Apache Kafka event stream (`unespvoice.events`).
- **Reactive Web Interface (`frontvoice/`)**: Built with Vue 3, TypeScript, Vite, Pinia, Vue I18n, and Vuestic UI for managing Projects, `.unpv` Packages, Timelines, Organizations, and Join Solicitations.
- **Machine-Readable Dataset Export**: External AI/ML pipelines can discover and stream public datasets via `GET /api/datasets/export/`.
- **Open Source & Privacy-First**: MIT-licensed with strict `.gitignore` rules preventing accidental commits of `.env` secrets, participant datasets, raw EEG/audio files, or private documents.

---

## Quick Start (Docker Compose)

1. **Copy the environment template** (never commit `.env`):
   ```bash
   cp .env.example .env
   ```

2. **Start PostgreSQL, Django API, and Vue Frontend**:
   ```bash
   docker compose up -d --build
   ```
   To also start the optional Apache Kafka broker & consumer worker:
   ```bash
   KAFKA_ENABLED=True docker compose --profile kafka up -d --build
   ```

3. **Optional: Seed synthetic sample data** (uses synthetic bytes only — no real participant data):
   ```bash
   docker compose exec backvoice python manage.py seed_demo
   ```

4. **Access the services**:
   - **Web Platform**: http://localhost:8080
   - **REST API**: http://localhost:8000/api/
   - **Interactive API Docs (Swagger)**: http://localhost:8000/api/docs/
   - **Public AI/ML Dataset Manifest**: http://localhost:8000/api/datasets/export/

---

## Repository Structure

```text
unespVoice/
├── backvoice/                  # Django REST backend & .unpv specification package
│   ├── backvoice/              # Django project settings & root URLs
│   ├── main/                   # Models, serializers, views, auth, Kafka pipeline, tests
│   ├── unpv/                   # Lossless .unpv container library & CLI
│   ├── Dockerfile
│   └── requirements.txt
├── frontvoice/                 # Vue 3 + TypeScript + Vuestic UI frontend
│   ├── src/
│   │   ├── pages/              # Dashboard, Projects, Imagined Speech (.unpv), Orgs, Auth, FAQ
│   │   ├── services/api.ts     # Typed REST API client
│   │   └── stores/             # Pinia stores (auth & global state)
│   ├── Dockerfile
│   └── nginx.conf
├── docs/                       # Complete technical documentation
│   ├── architecture.md
│   ├── unpv-specification.md
│   ├── api-reference.md
│   └── deployment-and-security.md
├── .github/                    # Issue/PR templates & GitHub Actions CI
├── docker-compose.yml
├── .env.example
├── .gitignore
├── LICENSE                     # MIT License
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
└── SECURITY.md
```

---

## Documentation

- [System Architecture & Database Model](docs/architecture.md)
- [`.unpv` Lossless File Format Specification & CLI](docs/unpv-specification.md)
- [REST API Reference](docs/api-reference.md)
- [Deployment, Privacy (LGPD/GDPR) & Git Security](docs/deployment-and-security.md)

---

## Contributing & License

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md).
This project is licensed under the [MIT License](LICENSE).
