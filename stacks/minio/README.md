# MinIO – S3-compatible object storage

MinIO is deprecated here: it no longer publishes community container images.

> Use [RustFS](../rustfs/README.md) for new deployments. Its README describes
> the migration.

[MinIO](https://min.io/) is a high-performance, S3-compatible object store. Use it as a backend for backups (e.g. the `restic` stack), application uploads, logs, and other large objects.

**Website:** https://min.io/  
**Docs:** https://docs.min.io/  
**Docker image:** https://hub.docker.com/r/minio/minio  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Set `MINIO_IMAGE` to a reviewed source-built local image or immutable registry reference before a new deployment. See [image availability](#image-availability).
   - Set:
     - `MINIO_ROOT_USER` – access key (e.g. `openssl rand -hex 16`),
     - `MINIO_ROOT_PASSWORD` – secret key (e.g. `openssl rand -base64 32`),
     - `MINIO_BROWSER_REDIRECT_URL` – required when behind Caddy; use the `/console/` path (e.g. `https://minio.yourdomain.com/console/`).
2. **Deploy**

   ```bash
   docker compose --env-file stack.env up -d
   ```

3. **Access**
   - MinIO serves:
     - S3 API on port `9000`,
     - Web console on port `9001`.
   - Put it behind Caddy on `ingress-admin`. Use path routing: `/console/` → `minio:9001`, `/` → `minio:9000`.

## Deploying via Portainer

1. **Stacks** → **Add stack** → paste the contents of `docker-compose.yml`.
2. **Environment variables** (required):
   - `MINIO_IMAGE` for a fresh deployment: a reviewed source-built image reference,
   - `MINIO_ROOT_USER` – access key (e.g. `openssl rand -hex 16`)
   - `MINIO_ROOT_PASSWORD` – secret key (e.g. `openssl rand -base64 32`)
   - `MINIO_BROWSER_REDIRECT_URL` – required when behind Caddy (e.g. `https://minio.yourdomain.com/console/`)
3. Ensure the **ingress-admin** and **backup** networks exist.
4. Deploy.

## Configuration

| Item        | Details                                                                 |
| ----------- | ----------------------------------------------------------------------- |
| **Access**  | Via Caddy: `/console/` → `minio:9001`, `/` → `minio:9000` (path routing) |
| **Network** | `ingress-admin` for Caddy; isolated `backup` for Restic/Kasm          |
| **Image**   | `MINIO_IMAGE` selects the reviewed build; historical pinned fallback                                                   |
| **Storage** | `minio_data` volume for object data and metadata                       |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example): path routing with `handle_path /console*` and `request_body max_size 0` |

For one-time setup and how other stacks use this backend, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

## Secret delivery

A secrets manager can own `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD`. Import the
existing credentials without rotating them during adoption because dependent S3
clients may use the same identity. Deliver only these keys to a mode-0600 local
cache outside Git, inside a mode-0700 directory. Supply it through the recorded
Compose wrapper, verify the complete effective model, and then remove migrated
assignments from `stack.env` and any separate `.env` mirror. A plain Compose
invocation cannot supply removed credentials. The verified cache permits startup
during a secrets-manager outage. Keep storage recovery credentials independently
recoverable and preserve the existing buckets, objects, metadata, and client
permissions.

## Image availability

The upstream community edition is distributed as source only. Its historical
Docker Hub image may no longer be available, and a cached image does not prove
that its server or base packages are current. Follow the [upstream release
instructions](https://github.com/minio/minio/releases) to build a reviewed source
revision with a supported toolchain. Retain the verified local image, or publish
it to an operator-controlled registry and pin it by digest. Select it through
`MINIO_IMAGE`. The historical default supports existing cached deployments. It is
not a current upstream binary distribution. Retain the compatible current
image until a complete storage backup has been restored in isolation and S3 data,
metadata, credentials, and dependent application behavior have passed the new
image's checks. Keep external writers unadmitted during preservation checks.
Restore the original service binding only after acceptance, then verify client
reachability. Preserve new writes if a later check is inconclusive. Treat adopting another
storage implementation as a separate data migration.

The source-only security release `RELEASE.2025-10-15T17-29-55Z` fixes the upstream
session-policy issue. A rebuild must also update its Go toolchain and runtime
base. Keep the source revision, complete build inputs, image identity, and native
version evidence with the deployment records. This repository does not publish a
MinIO image. See the [upstream release](https://github.com/minio/minio/releases/tag/RELEASE.2025-10-15T17-29-55Z).

## Using with other stacks

- **Restic** – point `RESTIC_REPOSITORY` at MinIO, for example:

  ```bash
  RESTIC_REPOSITORY=s3:http://minio:9000/restic
  ```

  and set `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` to match `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD`.

- **Outline, Firefly-III, etc.** – you can use MinIO as an S3 backend where those apps support S3 storage. Configure the app with:
  - S3 endpoint: `http://minio:9000` (inside Docker),
  - appropriate access/secret keys,
  - bucket name and region as required by the app.

- **Kasm** – create a bucket (e.g. `kasm`) for S3-based persistent profiles. In Kasm **Settings** → **Storage** set Object Storage Key/Secret to your MinIO credentials; if available set the S3 endpoint to `http://minio:9000`. In each workspace set **Persistent Profile Path** to e.g. `s3://kasm/profiles/{homelab-user}/`. See [stacks/kasm/README.md](../kasm/README.md#optional-minio-s3-persistent-profiles).

## Notes

- For TLS termination, use Caddy in front of MinIO; MinIO itself runs with HTTP inside the Docker network.
- The example pins historical image content by digest. Review source-only image availability before a new deployment or update.
