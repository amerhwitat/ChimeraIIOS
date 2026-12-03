# VoiceConnect peer-to-peer mode

VoiceConnect combines browser-native WebRTC audio and data channels with an optional authenticated WebSocket signaling relay. The relay exchanges connection setup messages only; voice media and chat travel over the peer-to-peer WebRTC connection.

## Automatic signaling

1. Install Node.js and the `ws` dependency from `tools/network/package.json`.
2. Install `services/network/chimera-signaling.service` and `services/network/signaling.env.example` using the OS service packaging.
3. Keep the relay bound to loopback (`127.0.0.1`) by default. Generate a strong shared room token with `openssl rand -hex 32`, place it in `/etc/chimera/signaling.env` as `CHIMERA_SIGNAL_TOKEN`, and protect that file with root-only read access.
4. If peers connect from other machines, put a TLS/WSS reverse proxy in front of the loopback relay. The proxy must not expose the plain WS listener. The relay validates the shared join token; do not expose it without TLS.
5. Start the service only after configuration: `systemctl enable --now chimera-signaling.service`.
6. In VoiceConnect, enter the WSS URL, room name, display name and shared token; connect to the relay, select the intended peer and choose **Call selected peer**. The relay announces presence and forwards SDP offer/answer messages.
7. If the relay is unavailable, use the manual SDP offer/answer controls.

## ICE and connectivity

- The default ICE configuration uses a public STUN service for address discovery.
- Users can configure additional STUN/TURN servers in the VoiceConnect P2P panel using the ICE-server JSON field; administrators can also set `window.CHIMERA_VOICECONNECT_ICE_SERVERS` before loading the desktop. The value is an array of WebRTC `RTCIceServer` objects. TURN is recommended for restrictive NATs, carrier networks and enterprise firewalls. ICE credentials remain in the current page memory and are not persisted.
- The browser waits for ICE gathering before sending SDP. If gathering times out or a direct path cannot be established, configure a TURN relay and retry.
- Microphone audio is requested when a peer session starts. Camera video is optional and can be enabled before starting the next call; both peers must enable camera capture for a two-way video call. If media capture is unavailable, the encrypted data-channel chat can still work.

## Security boundaries

- WebRTC media uses DTLS-SRTP and the data channel uses DTLS. The signaling relay does not proxy audio/video or read data-channel messages.
- The shared relay token controls room admission, not individual identity. It is not an end-to-end identity proof. Verify the intended peer out of band before accepting a call.
- Use WSS for remote signaling. Plain WS is accepted by the UI only for loopback development.
- No account directory, identity provider, group calling, screen sharing, or native audio-device routing is claimed yet.
- A successful connection is shown only by the peer connection/data-channel state; a call-history entry or microphone meter is not proof of a connected call.

This is a clean-room WebRTC implementation. It does not copy proprietary DirectPlay or Microsoft Voice code.
