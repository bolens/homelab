# Snowflake Relay

Snowflake is a Tor pluggable transport proxy that helps censored users reach the Tor network via WebRTC.

**Website:** https://snowflake.torproject.org
**Source:** https://gitlab.torproject.org/tpo/anti-censorship/pluggable-transports/snowflake

## Usage

Runs as a background relay daemon with no web UI. The container connects to the Tor broker and forwards WebRTC traffic from censored users. No interaction needed after deployment.

## Setup

1. Copy `stack.env.example` to `stack.env` and adjust optional values.
2. No environment variables are required. The proxy uses the Tor Project's default broker and STUN servers.
3. Deploy: `docker compose up -d`

## Image

The stack uses the Tor Project's official `thetorproject/snowflake-proxy`
image, pinned by digest. The previously referenced
`ghcr.io/keroserene/snowflake-proxy` image is no longer published. The
official proxy ignores the old `STUN_URL` and `LOG` variables; remove them from
an existing `stack.env`.

## Notes

- Running a Snowflake proxy helps censored users; it does not route exit traffic, low legal risk.
- Requires outbound UDP (WebRTC) to be unrestricted on your firewall.
- No inbound port forwarding is required; the proxy initiates outbound connections.
