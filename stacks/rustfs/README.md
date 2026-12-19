# RustFS

[RustFS](https://rustfs.com) is an S3-compatible object store written in Rust.
This stack replaces the deprecated MinIO stack, which no longer publishes
community container images.

The previous store is documented in [`stacks/minio`](../minio/README.md).

- **Repository:** <https://github.com/rustfs/rustfs>
- **Admin CLI:** [`rustfs/rc`](https://github.com/rustfs/cli), which replaces `mc`

## Setup

1. Copy `stack.env.example` to `stack.env`. Set the root credentials and
   `RUSTFS_CONSOLE_ORIGIN`, or deliver them through a private secret cache.
2. Run `./prepare-stack.sh`. It copies the examples and ensures the
   `ingress-admin` network exists. It does not start containers.
3. Deploy with Arcane, or `docker compose --env-file stack.env up -d`.
4. Add `caddy_snippet.conf` and reload Caddy.

The container runs as UID 10001 with a read-only root filesystem, no
capabilities and no host ports. Object data lives in the `rustfs_data` volume,
logs in `rustfs_logs`.

## Hostnames

The S3 API and console share one origin, because the console derives its API
address from the page origin.

| Path on `s3.example.com` | Target | Access |
| --- | --- | --- |
| `/rustfs/console/` | console, port 9001 | owner guard |
| `/rustfs/admin/*` | admin API, port 9000 | owner guard |
| `/` from a browser | redirect to the console | none |
| everything else | S3 API, port 9000 | SigV4 credentials |

`rustfs.example.com` redirects to the console. Allow uploads up to the largest
object you store; the example allows 5 GB per request, and larger objects use
multipart uploads.

## Credentials

Use the root credentials for administration only. Give each application its
own service account limited to its bucket:

```sh
rc admin service-account create root/ "$ACCESS_KEY" "$SECRET_KEY" \
  --policy app-policy.json --description app-name
```

`rc` prints the secret key after creating an account. Discard that output in
scripts and keep the value only in your secret store. Pass credentials to `rc`
through `RC_HOST_<alias>=https://KEY:SECRET@host` in a private env file rather
than on the command line.

## Migrating from MinIO

1. Deploy RustFS alongside MinIO. Put both on a shared network.
2. Read each bucket's settings from MinIO: anonymous access, lifecycle rules,
   CORS and versioning.
3. Create each bucket and copy it with `rc mirror src/<bucket> dst/<bucket>`.
   Compare `rc du` totals and the key, size and ETag of every object.
4. Recreate lifecycle rules. Copied objects get new modification times, so
   expiry restarts from the copy.
5. Recreate application service accounts. An account can keep its existing
   access key and secret, so clients that cannot change credentials keep
   working. Verify each account's allowed and denied operations.
6. Point clients at the new endpoint, or temporarily route the old hostname to
   RustFS. Stop MinIO and keep its volume until rollback is no longer needed.

MinIO IAM users, policies and service accounts are not copied. Recreate them.

## Backups

`rustfs_data` holds application objects. Back it up with the host's Restic
volume backup. Quiesce writers, or accept crash-consistent copies of
independent objects.
