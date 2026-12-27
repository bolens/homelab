# Lanraragi

Tag-based comic and manga archive manager. Upload or drop CBR, CBZ, PDF, and other archives; organize with namespaced tags and plugins for metadata. Good for large, tag-heavy libraries (e.g. doujinshi, manga). Reads from archives without extracting.

**Homepage:** https://github.com/Difegue/LANraragi  
**Docs:** https://sugoi.gitbook.io/lanraragi  
**Docker:** https://hub.docker.com/r/difegue/lanraragi  

Access via Caddy at **https://lanraragi.yourdomain.com** (or your configured hostname).

## Quick start

1. Copy `stack.env.example` → `stack.env` (optional: set `TZ`, `LRR_UID`, `LRR_GID`).
2. From the stack directory: `docker compose up -d`.
3. Open the web UI; upload archives or place files in the content volume. Use the tag system and plugins (Settings → Plugins) to fetch metadata.

**Arcane:** Create an Arcane project → paste `docker-compose.yml` → set env vars → deploy.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `lanraragi:3000`) |
| **Network** | `ingress-public` for dedicated Caddy-to-service traffic |
| **Images** | `difegue/lanraragi:latest` |
| **Storage** | Named volumes: `lanraragi_content`, `lanraragi_database`, `lanraragi_thumb`; or bind-mount content |

## Library interoperability

LANraragi keeps its archive collection in a dedicated writable volume. Do not
point that volume at the Calibre, Kavita, Komga, or Mylar library roots: those
applications use different metadata and file-management rules, and sharing one
writable directory risks conflicting moves or deletions.

For an archive that should also appear in Kavita or Komga, keep the managed copy
under `/mnt/unraid/media/comics` or `/mnt/unraid/media/manga` and import a copy
into LANraragi. Kavita and Komga mount those shared roots read-only.

## Caddy reverse proxy

Add a site block for the Lanraragi hostname (e.g. `lanraragi.yourdomain.com`):

```
lanraragi.yourdomain.com {
	reverse_proxy lanraragi:3000
}
```

## Health and monitoring

Lanraragi does not expose a dedicated health endpoint. Use a generic HTTP check to the app URL (e.g. `https://lanraragi.yourdomain.com`) in Uptime Kuma.
