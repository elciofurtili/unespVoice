# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in **unespVoice**, please do **not** disclose it publicly via a GitHub issue before maintainers can review it.

Instead:
1. Use GitHub's **Private Vulnerability Reporting** ("Security" -> "Advisories" -> "Report a vulnerability") on the repository if enabled, or contact the maintainer directly.
2. Include a clear description of the issue, affected component (`backvoice`, `frontvoice`, `unpv`), steps to reproduce, and potential impact.

## Security Best Practices for Deployments

- Always generate a unique `DJANGO_SECRET_KEY` and set `DJANGO_DEBUG=False` in production.
- Never commit `.env` files, database dumps, or raw non-anonymized participant data.
- Configure `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` strictly for your domain.
- Serve the application behind HTTPS in production.
- Remember that `.unpv` archives are ZIP-based containers: `backvoice.unpv` enforces path-traversal validation (`zip-slip` protection) and XML entity-expansion protection (`defusedxml`/safe `ElementTree` validation) during inspection and extraction.
