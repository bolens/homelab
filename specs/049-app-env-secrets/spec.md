# Password Pusher and Maloja secret delivery

## User scenarios and acceptance

Operators can retrieve the existing Password Pusher and Maloja credentials from
their respective Infisical production projects. The ordinary deployment paths
read restricted local caches, including during an Infisical outage. Missing
caches block managed recreation.

Existing pushes, accounts, scrobbles and integration settings remain usable.
Verify a Restic recovery point and isolated database readability before changing
the deployments. After recreation, compare the effective runtime and native
records with the baseline, then remove redundant plaintext assignments.

## Requirements

- Preserve existing credential bytes, image contents, mounts, resource limits,
  network attachment and deployment ownership.
- Check exact Infisical read-back and reject an unexpected change on refresh.
- Keep private delivery caches and native app state available to their consumers.
- Remove obsolete imports and duplicate env entries after verification.
- Keep existing Restic retention and exclude media payloads.

## Scope

This batch covers Password Pusher's configured encryption and session keys and
Maloja's configured admin password and provider credentials. Existing native
application data, unrelated settings and credentials remain under their current
owners.
