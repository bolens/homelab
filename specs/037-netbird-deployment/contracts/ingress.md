# Ingress and credential contract

| Interface | Requirement | Acceptance evidence |
| --- | --- | --- |
| Public HTTPS | Trusted TLS, canonical origin, direct TCP 443 | Public certificate issued and native clients connected |
| Management/signal | Native HTTP/2 gRPC, h2c Caddy upstream | Two native agents connected to both services |
| Relay | Authenticated WebSocket relay through HTTPS | Forced-relay bidirectional traffic, no packet loss |
| STUN | Direct UDP 3478 and origin DNS address | Native agent STUN availability and binding probes |
| Dashboard/OIDC | Same canonical origin, existing owner, no open setup | OIDC PKCE login, setup false, unauthenticated API 401 |
| Secret delivery | Local private config, exact keys in Infisical | Read-back comparison and restart with no fetch |
| Maintenance | Pinned releases, verified recovery before update | Restic archive equality and five SQLite integrity checks |

No public HTTP tunnel or interactive Cloudflare Access gate may replace native
control-plane authentication. Public examples contain placeholders only.
An independent offsite peer test remains an operator check.
