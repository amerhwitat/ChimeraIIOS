# Chimera II network signaling relay

The optional WebSocket signaling relay supports VoiceConnect, Network Hub and Game Center. It forwards peer-presence and WebRTC SDP setup messages only; WebRTC carries media and encrypted data directly between peers.

## Local development

```sh
cd tools/network
npm install
CHIMERA_SIGNAL_HOST=127.0.0.1 CHIMERA_SIGNAL_TOKEN="$(openssl rand -hex 32)" npm start
```

The default endpoint is `ws://127.0.0.1:8780`. The server refuses to start unless `CHIMERA_SIGNAL_TOKEN` is set, even when bound to loopback. Configure the same strong token in each authorized VoiceConnect client. The token is required because a local reverse proxy can expose a loopback listener to remote peers.

## Host service

Install `services/network/chimera-signaling.service` and copy `services/network/signaling.env.example` to `/etc/chimera/signaling.env`. Generate a strong token with `openssl rand -hex 32`; protect the environment file with root-only permissions. The service is not enabled automatically.

Keep the relay on loopback. For remote peers, use a TLS/WSS reverse proxy and pass the shared token through the client join handshake. Never expose plain WS to untrusted networks. The token grants room admission, not personal identity verification.

## VoiceConnect

VoiceConnect supports both automatic signaling through the relay and manual SDP exchange as a fallback. Configure additional STUN/TURN servers through `window.CHIMERA_VOICECONNECT_ICE_SERVERS` in the desktop bootstrap. TURN is recommended for networks where direct ICE connectivity fails.
