# Infisical secret delivery

Infisical owns managed credential values. Applications still need their native
credential files or database records, and environment-based deployments need
a private delivery cache for offline restarts. Moving a value into Infisical
does not rotate it or remove those required consumers.

Use one project per stack and a consistent description: the service's purpose,
the production environment and path, the credentials it holds, and the native
state or integrations that must survive changes. Use `prod:/` for production.
Keep bootstrap credentials separate from verified current credentials.

## Adopt a running stack

1. Record the owning project, effective configuration, immutable image,
   persistent paths and native application records privately. Check dependent
   consumers before changing a credential.
2. Verify a current [Restic recovery point](BACKUP-AND-RECOVERY.md) for affected
   configuration and application data. Restore it in isolation and check file
   bytes, metadata and database readability before changing persistent inputs.
3. Import existing values without rotation. Read them back exactly. Capture
   recoverable configured client, service and signing secrets as well as env
   assignments. Password hashes and encrypted application databases remain
   native recovery state, not recoverable plaintext passwords.
4. Build a deployment wrapper with an explicit owner-only delivery cache.
   Resolve its complete configuration privately and compare environment,
   mounts, networks, processes, ports, privileges and resource limits with the
   running service. Preserve the actual deployment owner and unrelated settings.
5. Remove migrated assignments from obsolete local env inputs after the new
   delivery path passes. Preserve non-secret configuration. Generated installers
   may require rendered credential files for preparation. Keep those private,
   document their owner and refresh them from the manager when needed.
6. Verify native authentication and application records. Test deployment
   rendering from the local cache without fetching from Infisical. A running
   container alone does not prove a later recreation will use the new inputs.

Keep cache directories at mode `0700` and cache files at `0600`. Restrict native
files to the accounts that need them. Never print exported values, resolved
Compose models, keys or database contents into shared logs. Do not source env
files as shell code.

## Refresh and rotate

Fetch into a private candidate and replace the cache atomically after validation.
A failed fetch must preserve the accepted cache. Reject unexpected value changes
until server and client rotation is coordinated. A cache refresh does not change
a running container, an existing database password or a native signing identity.

Arcane projects keep their caches inside the project directory: `.env` for
values used in Compose interpolation and `secrets/*.env` for `env_file`
inputs, owned by the Arcane worker with mode `0600`. Arcane cannot run an
Infisical launcher, so refresh these caches from Infisical and keep
`compose.yaml` free of resolved values.

For an [Arcane-adopted application](../stacks/arcane/README.md#optional-native-automations),
refresh the accepted private Compose source rather than an obsolete deployment
wrapper. Preserve its mutable image reference, updater labels and pull policy
while verifying that recreation uses the same image content. Leaving an image
ID or digest in the accepted live source disables automatic updates. Recheck
project discovery and effective updater eligibility after credential delivery.

Verify bootstrap settings against the current service before calling them active
credentials. Initialization variables may be stale after first setup. A hashed
token cannot be recovered by copying its hash. Use the application's documented
recovery procedure when necessary, with a verified backup and a separate check
that existing users, integrations and data survive.

## Update and recover

Review compatible image candidates separately from secret delivery. Before an
image update, quiesce affected writers or take a consistent native database dump.
Use Restic for application data and verify an isolated restore. Rehearse the
candidate without production writers, hardware control, outbound notifications
or external integration side effects. Verify stable native records and intended
authentication, then deploy with the same credential bindings.

Keep the prior compatible image and verified recovery point until acceptance.
If data verification fails, stop the writer and recover matching data and
configuration with that image. After acceptance, remove operation-owned imports,
database staging and disposable restores. Keep required consumer files, delivery
caches and compact receipts. Preserve Restic's normal retention policy.
