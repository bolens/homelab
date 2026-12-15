# Implementation plan

Add an optional Caddy ingress for TLS on a loopback-published port. Independent NetBird and Tailscale listeners forward TCP to that port. Cloudflare DNS-01 issues the certificate for a separate hostname and NetBird split DNS selects the primary address and a DNS-only record points to the Tailscale fallback. Deliver the existing DNS credential through Infisical and keep certificate state in a dedicated Docker volume.

Forward requests through the existing Caddy origin so both routes enforce the same WebDAV authentication and path rules. Verify a full-size disposable transfer through the private route, anonymous denial, and reachability of the public endpoint.
