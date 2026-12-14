# BookOrbit

BookOrbit indexes ebooks, PDFs, audiobooks, comics, and manga and serves them
through its browser readers and player. See the [upstream project](https://github.com/bookorbit/bookorbit)
for supported formats and clients.

1. Copy `stack.env.example` to `stack.env`. Set `APP_URL` to the intended
   HTTPS origin and point each media variable at an existing library directory.
   Verify the filesystem is mounted and the application UID/GID can read it.
2. Run `./prepare-stack.sh`. It preserves local configuration and requires
   existing media directories.
3. Create a BookOrbit project in [Infisical](../infisical/README.md) and store
   separate random values for `POSTGRES_PASSWORD`, `JWT_SECRET`, and
   `SETUP_BOOTSTRAP_TOKEN`. Preserve these values across deployments. Assign a
   deploy identity with read access to the selected environment and path.
4. Run Compose through an authenticated Infisical CLI session, supplying your
   project ID and environment. The injected variables take precedence over
   the example placeholders in `stack.env`.

   ```sh
   infisical run --projectId "$BOOKORBIT_PROJECT_ID" --env=prod -- \
     docker compose --env-file stack.env config --quiet
   infisical run --projectId "$BOOKORBIT_PROJECT_ID" --env=prod -- \
     docker compose --env-file stack.env up -d --wait
   ```

5. Install the Caddy snippet with the real hostname and validate and reload Caddy.
   Publish the hostname on the existing Cloudflare Tunnel to the Caddy listener.
   Check that `/api/v1/health` reports an available database.
6. Open BookOrbit at `APP_URL` and create the first administrator through the
   setup form using the Infisical bootstrap token. Create libraries under
   `/books/audiobooks`, `/books/ebooks`, `/books/comics`, and `/books/manga`.
   Choose book-per-folder for chapter-based audio and book-per-file for series
   directories containing separate comic or manga volumes. Enable scheduled
   scans for shared storage. Verify anonymous library API requests return 401.

The application and PostgreSQL publish no host ports. BookOrbit uses the
existing `ingress-admin` network for Caddy. Media mounts are read-only. Changes
to library settings and metadata are stored in BookOrbit's database. Features
that write back to existing media files require writable storage.

### Additional ebook roots

Set `EXTRA_EBOOKS_PATH` and `EBOOK_IMPORTS_PATH` to existing directories and
add `-f docker-compose.yml -f docker-compose.extra-ebooks.yml` to both Compose
commands. In BookOrbit, add `/books/extra-ebooks` and `/books/ebook-imports` as
separate libraries to track where editions came from. Both mounts are read-only.

### Backup and recovery

Back up `bookorbit_data`, an application-consistent PostgreSQL dump, deployment
configuration, and recovery access to the Infisical secrets. The shared media
is managed separately. See [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md).
