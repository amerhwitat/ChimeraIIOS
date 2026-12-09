# Cross-OS node discovery and rendezvous protocol

Status: **architecture contract only**. This document does not claim that a public rendezvous service, TURN relay, VPN provider, or internet-wide peer discovery deployment exists.

## Goals

ChimeraIIOS, OctavianOS, and LinuxKoronos clients should be able to discover and connect to the same node population without depending on an OS-specific wire format. LAN discovery and internet rendezvous are separate mechanisms and must be shown separately in the UI.

## Transports

1. **LAN discovery:** DNS-SD service type `_chimera-node._tcp.local.`. Advertise only an opaque node ID, protocol version, TCP port, and supported capabilities. Do not publish a public IP, username, device serial, or model data in DNS-SD TXT records.
2. **Internet rendezvous:** HTTPS API over TLS 1.2 or newer. The client authenticates before registration or lookup. WebSocket over TLS may carry live presence; HTTPS polling is the fallback where WebSocket is unavailable.
3. **Peer transport:** WebRTC data channels or a separately versioned authenticated TCP transport. ICE/STUN can assist NAT traversal. TURN is required when direct paths fail; relay credentials must be short-lived and scoped. Do not treat STUN as a relay or promise connectivity without TURN capacity.
4. **Legacy LAN UDP:** Keep the existing VCHM UDP discovery isolated behind an adapter. It is not wire-compatible with the Aurora WebRTC/WebSocket engine and must not be presented as internet discovery.

## Versioned message envelope

All application messages use UTF-8 JSON with these required fields:

```json
{
  "protocol": "koronos-node/1",
  "type": "presence|lookup|connect|disconnect|capabilities|model-offer",
  "request_id": "random-per-request-id",
  "node_id": "opaque-random-node-id",
  "issued_at": "RFC3339 UTC timestamp",
  "expires_at": "RFC3339 UTC timestamp",
  "payload": {}
}
```

Reject unknown major protocol versions, expired messages, duplicate request IDs, malformed UTF-8, oversized payloads, and messages whose authenticated subject is not authorized for the requested node or operation.

## Authentication and authorization

- Use an established identity provider (OIDC/OAuth 2.1 authorization-code flow with PKCE for interactive clients) or a deployment-managed mutual-TLS identity for headless nodes.
- Never embed client secrets, shared administrator tokens, TURN long-term credentials, or signing keys in an APK, ISO, desktop bundle, or repository.
- Keep access tokens in the platform secure credential store. Use short expirations, audience restrictions, refresh-token rotation, revocation, and explicit sign-out.
- Require explicit user approval before accepting a peer, sharing a model, exposing a node, or enabling remote control.
- Bind model exchange to a user-approved workspace and signed manifest. Treat received JSON/model files as untrusted input; enforce size limits, schema validation, malware scanning where available, and provenance records.

## Privacy and network diagnostics

- Public-IP lookup is opt-in and must identify the external service contacted. Do not infer the user's street address from an IP address.
- ISP blocking diagnostics may compare DNS resolution and HTTPS reachability to multiple independent endpoints. Report evidence such as DNS failure, TLS failure, timeout, or HTTP status; do not claim definitive ISP censorship from a single failed endpoint.
- Never silently enable a VPN, proxy, packet tunnel, or system-wide proxy. Show provider, route scope, permissions, and disconnect control before activation.
- Do not upload browsing history, contacts, private application data, or model contents as part of peer discovery.

## Compatibility and acceptance gates

A release claiming cross-OS interoperability must pass:
- shared JSON conformance vectors on all three clients;
- authenticated registration, lookup, connect, disconnect, token expiry, and revocation tests;
- LAN discovery tests with multicast enabled and denied;
- direct peer connection and TURN-relayed connection tests across distinct NATs;
- offline, captive-portal, proxy, DNS-failure, and TLS-failure tests;
- model-manifest signature, authorization, size-limit, and corruption tests;
- explicit opt-in/out and data-retention tests.

## Current implementation boundary

Existing LAN DNS-SD discovery and Android network diagnostics are local/client-side features. The native VCHM UDP engine and Aurora WebRTC/WebSocket engine remain separate transports. No shared authenticated rendezvous endpoint, TURN service, provider integration, or cross-OS interoperability acceptance is asserted by this specification.
