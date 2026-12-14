# Plan

Use an opt-in Compose env-file override for portable installations. The running
Password Pusher deployment uses the standard local Compose override. Add the
same required raw env-file binding to Maloja's existing Arcane project source
and retain its image tag, pull policy and updater labels.

Back up the accepted deployment inputs, affected application volumes and a
consistent Infisical database dump in the existing Restic repository. Restore
into disposable private storage and verify file and database readability.
Compare effective Compose models, recreate only the affected services with the
existing images and check runtime settings, native records and readiness.
Preserve the prior source and caches in encrypted recovery material before
retiring plaintext duplicates.

The public changes preserve standalone installation, preparation behavior,
metadata and ingress. Verify the public overrides with synthetic inputs and run
the repository validation gate.
