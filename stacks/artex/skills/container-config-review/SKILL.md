---
name: container-config-review
description: "Review supplied Docker Compose and container metadata for exposure, privilege and persistence risks without controlling the Docker host."
---
# Container configuration review

Work from the Compose files, Dockerfiles, image metadata and selected runtime inspection supplied by the operator. If host Docker access is unavailable, report the evidence gap. Do not assume the ARTEX runtime has permission to control the host daemon.

Trace published ports, host networking, privileged mode, added capabilities, devices and Docker socket mounts. For each finding, name the service, exact configuration field, intended trust boundary and concrete capability granted. Root inside a container alone does not establish host compromise.

Review writable binds, secret mounts, environment inputs, external networks and database reachability. Trace whether an application proxy actually needs each network. Distinguish declared Compose configuration from effective runtime state and identify override files that can change it.

Inspect image provenance, immutable references, runtime user, health checks and the documented update path. Review application data, keys and database persistence together. Identify missing backup coverage using supplied backup manifests and restore receipts. Do not claim recoverability from a healthy container or a snapshot name alone.

Provide a prioritized change list with compatibility effects, required restart or migration, and acceptance checks. Preserve existing data locations. Keep remediation commands as proposals unless host mutation is explicitly authorized. Never run destructive volume removal or print interpolated environment secrets.
