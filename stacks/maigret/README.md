# Maigret

OSINT tool: collect a dossier on a person **by homelab-user only**, checking thousands of sites and gathering available info from profile pages. No API keys. Fork of Sherlock with profile parsing, recursive search, and report export (HTML, PDF, XMind).

**Website:** https://maigret.readthedocs.io  
**Docs:** https://maigret.readthedocs.io  
**GitHub:** https://github.com/soxoj/maigret  
**Docker image:** https://hub.docker.com/r/soxoj/maigret  
**Releases:** https://github.com/soxoj/maigret/releases  

## Quick start

1. **Deploy:** `docker compose up -d` (or deploy it as an Arcane project).
2. **Access:** Open via Caddy (e.g. https://maigret.home or https://maigret.yourdomain.com).
3. In the web UI, enter one or more homelab-users, run the search, then view the graph/table and download reports (HTML, PDF, XMind).

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse proxy to `maigret:5000`) |
| **Networks** | `security-research` for research-tool communication; `ingress-admin` for Caddy |
| **Image** | `soxoj/maigret:latest` (pin a tag for production) |
| **Storage** | Named volume `maigret-reports` for generated reports |

The container runs the web interface (`maigret --web 5000`). For CLI-only runs (e.g. one-off homelab-user search), use the image directly:

```bash
docker run --rm -v maigret-reports:/app/reports soxoj/maigret:latest homelab-user --html
```

## Caddy reverse proxy

Example Caddy vhost:

```
maigret.home, maigret.local {
  tls internal
  reverse_proxy maigret:5000
}
```

Ensure the stack is on the `ingress-admin` network.

## Disclaimer

Use only for **educational and lawful purposes**. Ensure your use complies with applicable laws (e.g. GDPR, CCPA). See the [project disclaimer](https://github.com/soxoj/maigret#disclaimer).

## Start

From this directory: `docker compose up -d`.
