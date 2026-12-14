---
name: webhook-trust-review
description: "Assess webhook authentication, payload integrity, retry behavior and downstream permissions across owned Gitea, Woodpecker, n8n and notification integrations."
---
# Webhook trust review

Map the authorized producer, receiver, event types and downstream actions. Identify the actual webhook dialect and its documented signature or token scheme. Distinguish repository, organization and instance-wide hook scopes. Record which configuration owns the shared secret and which identity performs the resulting action.

Use a designated test repository or a no-op receiver fixture. Capture the exact body bytes used for signing. Compare a valid delivery with a changed body, missing signature and incorrect signature. Verify the receiver's resulting action, since a generic HTTP success can acknowledge a rejected or queued event.

Review retry and duplicate-delivery behavior against the integration's intended effects. Delivery identifiers and timestamps provide replay protection only when their validation and authenticity are established. Legitimate retries can repeat an event. A replay finding needs an unintended repeated action or authorization impact.

Trace event fields that select repositories, workflows, callback URLs, commands or target services. Use controlled values and synthetic markers. Avoid delivering a payload that deploys software, changes credentials or sends messages to other people unless the task explicitly authorizes that effect.

Report producer identity, verification boundary, receiver outcome and downstream privilege. Redact webhook tokens, signing secrets and private payload fields. Retest both valid events and rejected tampered deliveries after remediation, then remove task-owned no-op fixtures.

[Gitea webhook documentation](https://docs.gitea.com/usage/repository/webhooks/)
