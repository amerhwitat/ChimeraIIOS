# VoiceConnect ICE / STUN / TURN integration — ChimeraIIOS

Aurora's VoiceConnect frontend uses browser WebRTC for its peer media path and the
shared authenticated rendezvous service for signaling. The configuration in
`voice/voiceconnect.json` intentionally ships without a relay URL, server account or
credential.

## Runtime flow

1. An approved Aurora system node is explicitly selected by the user.
2. The OS credential broker supplies an in-memory bearer token through
   `global.CHIMERA_VOICECONNECT_AUTH_TOKEN()`. The token is not loaded from JSON or
   localStorage.
3. The browser obtains a single-use ticket from the configured HTTPS
   `signaling.ticket_endpoint`, then opens WSS using the
   `chm-vc-signal-1` and `vc-ticket.<ticket>` subprotocols.
4. If `ice.credentials_endpoint` is configured, the client requests short-lived
   TURN REST credentials from `POST /v1/turn-credentials` and combines them with
   explicitly configured STUN/TURN entries.
5. The browser creates `RTCPeerConnection`, exchanges SDP and trickled ICE candidates
   through the authenticated signaling socket, and reports connected only after
   WebRTC reaches its connected state.
6. TURN-only qualification sets `iceTransportPolicy: relay` and filters out
   non-relay servers. A successful ticket or credential response is not itself proof
   of relay connectivity.

## Security requirements

- Use HTTPS/WSS only outside isolated local test benches.
- The bearer token must come from an OS credential broker and remain in memory.
- TURN REST username/password are ephemeral and must never be saved to localStorage,
  exported settings, peer caches, model inputs or logs.
- The coturn shared secret remains on the server and is never sent to the browser.
- Directory discovery is opt-in; a listed peer is not proof of identity or consent.
- Keep Trusted Node Fabric approval and explicit user confirmation.
- Never scrape third-party account credentials, private peer lists, private IPs,
  unauthenticated open TURN servers or open proxies.

## Provisioning

Set these fields in the operator-managed `voice/voiceconnect.json`:
- `signaling.url`: WSS rendezvous endpoint.
- `signaling.ticket_endpoint`: HTTPS `/v1/signaling-ticket` endpoint.
- `ice.credentials_endpoint`: HTTPS `/v1/turn-credentials` endpoint.
- `ice.ice_servers`: optional operator-approved STUN/TURN servers.
- `ice.turn_only_profile.ice_servers`: optional operator-managed TURN-only servers.

Configure `RENDEZVOUS_TOKEN`, `TURN_SHARED_SECRET`, `TURN_URLS` and exact
`RENDEZVOUS_ALLOWED_ORIGINS` on the rendezvous host. Configure the matching coturn
`--static-auth-secret`, realm, public address, TLS certificate and relay firewall
range on the TURN host. Do not commit actual secrets.

## Current implementation / acceptance boundary

- Browser WebRTC signaling-ticket and TURN credential retrieval are implemented in
  `voiceconnect-transport.js`.
- The rendezvous service implements one-time signaling tickets and coturn REST
  credential generation.
- The coturn compose file is a deployment template; it is not a running relay.
- The current rendezvous bootstrap bearer token is not a full per-user account,
  billing, identity federation, revocation and abuse-management system.
- The separate native C++ VoiceConnect client has a libjuice adapter, but the native
  Android/iOS/desktop call engine is not yet wired through authenticated signaling
  and secure media.
- DTLS-SRTP or an equivalent reviewed secure media layer, full TURN-only external
  network tests, relay failover, device backgrounding and physical device acceptance
  remain release gates.
