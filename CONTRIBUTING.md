# Contributing to unespVoice

Thank you for your interest in contributing to **unespVoice**, an open-source platform for storing, organizing, and sharing imagined speech research data using the `.unpv` lossless container specification.

## Code of Conduct

By participating in this project, you agree to abide by our [Code of Conduct](CODE_OF_CONDUCT.md).

## How Can I Contribute?

- **Reporting Bugs:** Open an issue using the Bug Report template with steps to reproduce, environment details, and logs (never attach sensitive participant data or credentials).
- **Suggesting Features:** Open an issue using the Feature Request template describing the research or engineering use case.
- **Submitting Code / Documentation:** Fork the repository, create a feature branch, run tests and linters, and open a Pull Request.

## Development Workflow

1. Fork and clone the repository:
   ```bash
   git clone https://github.com/<your-username>/unespVoice.git
   cd unespVoice
   cp .env.example .env
   ```
2. Create a descriptive branch:
   ```bash
   git checkout -b feat/my-feature
   ```
3. Run backend tests and `.unpv` specification tests:
   ```bash
   cd backvoice
   python manage.py test
   ```
4. Run frontend lint, type-check, and build:
   ```bash
   cd frontvoice
   npm run build
   ```
5. Commit clear, atomic changes and open a Pull Request referencing any related issue.

## Data Privacy & Ethics (LGPD / GDPR Compliance)

- **Never commit** `.env` files, API tokens, passwords, private keys, or real participant EEG/audio recordings.
- All sample files used in tests must be synthetic/anonymized data generated programmatically.
- `.unpv` packages distributed publicly must be anonymized by the submitting research institution before upload, following local Ethics Committee (CEP/IRB) and data protection regulations (LGPD, GDPR).

## Licensing

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
