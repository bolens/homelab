# Acceptance evidence

Verified on 2026-11-20. These ten workloads completed their cutovers in order.

1. AnythingLLM
2. code-server
3. PhoneInfoga
4. Web Check
5. Slink
6. Naisho
7. Paperless-AI next
8. Paperless-GPT
9. Dozzle
10. Vane

Verified the pre-import Infisical recovery point using an isolated PostgreSQL
restore and a Redis checkpoint. Each stack had its own verified Restic recovery
point. The restores checked file bytes and metadata. The runtime checks
covered eight SQLite state files and compared protected rows where applicable.
Four payload mounts were inventoried and hashed in place.

Each service retained its image contents, process settings, mounts, network
attachments, privileges and deployment owner. All ten services were ready
after recreation. Compose rendered offline and rejected missing caches.
Code-server's native password login passed. The shared Paperless token
authenticated directly against Paperless-ngx on Grove. The relay probe was
inconclusive.

Verified 18 runtime credential bindings against 17 canonical Infisical
entries. Removed 36 old env or Compose assignments and the disposable
imports, staging and restores. Owner-only caches and encrypted recovery
points remain under their existing owners.

Deferred Meilisearch because its declared image could not be resolved
locally. Calibre-Web's baseline check hit a permission error. Zimi's
four-character project slug failed validation. Vane passed after retrying
with a longer slug. The deferred services passed final health checks.

`make validate` passed and skipped the externally generated PostHog bundle.
