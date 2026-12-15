---
name: netbird-isolation-review
description: "Assess NetBird peer, routed-resource and private-DNS isolation using an explicit allowed-and-denied connectivity matrix."
---
# NetBird isolation review

Inventory authorized peers, groups, resource policies, routing peers, legacy Routes, Networks and DNS assignments from read-only exports. Record configuration versions and test vantage. Keep setup keys and user tokens outside evidence.

Build an expected source-peer to destination-service matrix with protocol, port and intended allow or deny result. Distinguish routing-peer host services from forwarded network resources. Confirm which policy mechanism the deployed NetBird version uses. Consult current documentation for legacy route behavior, especially routes without access-control groups.

Use ordinary bounded connections from explicitly permitted client vantage points. Test both an allowed case and a denied case for administrative services. DNS resolution alone does not prove forwarding or authorization. Check private-name resolution, destination identity, routes and the actual service response. A failed connection can also reflect DNS, return routing or service availability.

For a service with public Cloudflare ingress and a private path, assess the authentication boundary on each path independently. Trace IPv4 and IPv6 where both are supported. Preserve an independent recovery transport before any separately authorized VPN or route change.

Report the matrix, observed path, matched policy, identity evidence and unresolved vantage gaps. Scope remediation to the owning policy or resource. Retest intended access and rejection from the same peers after a change.

[NetBird route access control](https://docs.netbird.io/manage/network-routes/access-control)
