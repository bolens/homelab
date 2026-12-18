# Documentation

Portable stack examples, shared standards, and operator deployment boundaries.

## Start here

| Need | Owning document |
| --- | --- |
| Use the project | [README.md](../README.md) |
| Change the repository | [AGENTS.md](../AGENTS.md) |
| Deliver or recover | [RELEASING.md](../RELEASING.md) |
| Plan substantial changes | [.specify/memory/project-guide.md](../.specify/memory/project-guide.md) |
| Non-negotiable constraints | [.specify/memory/constitution.md](../.specify/memory/constitution.md) |

## Architecture

Each stack is independently owned. Its Compose file, environment example, metadata, preparation,
ingress example, and README form one contract. [Stack metadata](STACK-METADATA.md) and [preparation
standards](PREPARATION-STANDARDS.md) define shared rules. [Catalog](STACK-CATALOG.md) and
[topology](TOPOLOGY.md) are generated views of those sources. [Retired stacks](RETIRED-STACKS.md)
lists removed examples and their replacements.

## Deployment and recovery

[Getting started](GETTING-STARTED.md) owns deployment setup. Read the selected stack README and its
dependencies before operating it. Preparation preserves existing configuration and does not start
containers. [RELEASING.md](../RELEASING.md) owns repository delivery. A merged example does not
prove a live stack is healthy.

For app-data-only Restic backups, restore checks and completed-operation cleanup,
follow [Backup and recovery](BACKUP-AND-RECOVERY.md). Media is verified in place,
not copied into operation backup trees.

## Database and state

Databases and volumes belong to individual stacks. There is no shared fleet schema or universal
migration command. The stack Compose mounts and README own persistence. Before an upgrade, identify
the database owner, backup method, restore procedure, and supported version transition. An older
image alone may not read an upgraded data directory. Keep dumps, credentials, and runtime data out
of Git.

## Documentation maintenance

Keep decisions, invariants, failure modes, and recovery requirements in the owning document. Link to
commands, defaults, schemas, and generated catalogs instead of copying them. Change the owner and
affected references together. Update this index when adding or moving a guide, and verify relative
links and heading anchors. Historical specs and audits describe their recorded revision, not current
runtime proof. A topic without an implementation stays explicitly unimplemented.

## Topic guides

- [Custom container images](CUSTOM-IMAGES.md)
- [MariaDB major upgrades](MARIADB-UPGRADES.md)
- [AI settings persistence](AI-SETTINGS-PERSISTENCE.md)

Cross-stack guides for operating and maintaining this Docker homelab. Application-specific setup
belongs in each stack's README; find one through the [stack catalog](STACK-CATALOG.md).

For plain-language service discovery and architecture guidance, use the [Homelab
Atlas](https://bolens.github.io/homelab/). This directory remains the technical reference for
deployment and operation.

## New deployment

1. Follow [Getting started](GETTING-STARTED.md) for prerequisites, preparation,
   deployment, and verification.
2. Use the [stack catalog](STACK-CATALOG.md) to choose a service.
3. Read that stack's linked README before copying examples or starting
   containers.
4. Refer to [Shared resources](SHARED-RESOURCES.md) only for the networks,
   storage, and shared services your selected stack needs.

## Architecture and shared configuration

| Guide | Use it for |
|---|---|
| [Topology](TOPOLOGY.md) | Generated overview of ingress, VPN, application, and monitoring relationships |
| [Shared resources](SHARED-RESOURCES.md) | Networks, storage, MinIO, Postfix, Ollama, DNS, and host-wide settings |
| [Environment variables](ENV-VARS.md) | Shared variable conventions, secret generation, and the per-stack variable index |
| [Cloudflare Access SSO](ACCESS-SSO.md) | Protecting tunnel hostnames with an identity provider or one-time PIN |
| [NetBird split DNS rollout](NETBIRD-SPLIT-DNS-ROLLOUT.md) | Staging private app access alongside Cloudflare Tunnel, with pilot gates and agent handoffs |
| [CrowdSec Cloudflare Worker](CROWDSEC-CLOUDFLARE-WORKER.md) | Enforcing CrowdSec decisions at Cloudflare's edge |
| [Monitoring and observability](MONITORING.md) | Choosing and connecting metrics, logs, probes, dashboards, and alerts |
| [Logging hardening](LOGGING-HARDENING.md) | Docker log rotation, Alloy access, and Loki migration |

## Operations

For application-data recovery points, isolated restores and task cleanup, follow
[Backup and recovery](BACKUP-AND-RECOVERY.md).

| Guide | Use it for |
|---|---|
| [Backup and recovery](BACKUP-AND-RECOVERY.md) | Restic app-data backups, restore verification and completed-operation cleanup |
| [Infisical secret delivery](INFISICAL-DELIVERY.md) | Canonical values, native consumers, offline caches and coordinated rotation |
| [Troubleshooting](TROUBLESHOOTING.md) | Health checks, exited containers, restart behavior, and common failures |
| [Arcane](../stacks/arcane/README.md) | Managing Docker hosts and connecting outbound agents |
| [Portainer recovery](../portainer/README.md) | Retained former manager definition and rollback |
| [Scripts reference](../scripts/README.md) | Validation, preparation, maintenance, and monitoring helpers |

For an application-specific failure, start with its stack README before using the cross-stack
troubleshooting guide.

## Maintainer reference

| Guide | Use it for |
|---|---|
| [Development workflow](DEVELOPMENT-WORKFLOW.md) | Local validation, secret scanning, CI, commits, and mirror pushes |
| [Preparation standards](PREPARATION-STANDARDS.md) | Contract and audit workflow for stack preparation scripts |
| [Stack metadata](STACK-METADATA.md) | `stack.yaml` schema, validation, and reviewed inference |
| [Stack catalog](STACK-CATALOG.md) | Generated index of every stack and its purpose |

Each `stacks/<name>/README.md` should describe the application, link to its upstream project and
image, and document its own prerequisites, configuration, deployment, verification, upgrade, and
troubleshooting details. Omit upstream link fields that do not apply.

- [Editor setup](../.vscode/README.md)
