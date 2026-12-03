# VoiceConnect peer-to-peer mode

VoiceConnect now includes a browser-native WebRTC peer mode in the desktop UI.

## Start a peer session
1. Open VoiceConnect and select **P2P**.
2. On the initiating device, choose **Create offer** and share the generated local SDP JSON with the intended peer over a trusted channel.
3. The peer pastes that JSON into **Remote SDP** and chooses **Apply peer description**. They share their generated local answer back.
4. The initiator pastes the answer and applies it. ICE negotiation then attempts a direct peer connection.
5. When the data channel opens, text messages can be sent. If microphone permission is granted in a secure browser context, audio tracks are added to the peer connection.

## Security and network limits
- WebRTC media and data channels use the browser's DTLS-SRTP/DTLS transport encryption.
- SDP is not an identity proof. Exchange it only with the intended contact over a trusted channel and verify the peer separately.
- STUN is configured for connectivity discovery. A TURN relay is not bundled; restrictive NATs, enterprise firewalls, and some carrier networks may prevent direct connectivity.
- Microphone capture requires browser permission and a secure context (HTTPS or localhost). If capture is unavailable, data-channel chat may still work.
- This implementation does not yet provide a hosted rendezvous directory, account/identity verification, TURN service, group calls, screen sharing, or native audio-device routing.
- The existing call-history/demo UI is not evidence of a connected call. Only the P2P panel's connected state indicates an established peer transport.

This is a clean-room WebRTC integration; it does not copy proprietary DirectPlay or Microsoft Voice code.
