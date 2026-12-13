# Vendored VoiceConnect shared C++ core

Upstream: https://github.com/amerhwitat/VoiceConnect-P2P
Pinned integration branch: `feat/mobile-rebuild-security-20261213`
Source commit before the crypto/ICE increment: `f89e25dc655679f0d46b05a6d2ea834738abd096`
Current source includes later commits for the ICE checklist and authenticated crypto API.

## Included modules
- JSON, discovery cache, peer approval/revocation and room-directory model.
- Group-room membership/moderation policy.
- ICE candidate-pair checklist, nomination and consent-expiry state model.
- Monocypher 4.0.2 (BSD-2-Clause OR CC0-1.0) with signed Ed25519 identity handshakes, ephemeral X25519 key agreement, SHA-512 HKDF directional keys and XChaCha20-Poly1305 authenticated encryption.
- Cross-platform CMake and CTest coverage for discovery, moderation, ICE state transitions, handshake verification and encrypted-message tamper rejection.

## Build and test
Requires CMake 3.20+, a C11 compiler and C++17 compiler.

```sh
cmake -S voice/native-core -B build/voiceconnect-core -DCMAKE_BUILD_TYPE=Release
cmake --build build/voiceconnect-core --parallel
ctest --test-dir build/voiceconnect-core -C Release --output-on-failure
```

Windows additionally links the system BCrypt random provider.

## Integration and release boundaries
This is a vendored, independently buildable library. It is not yet wired into the production OS shell, service manager, freestanding Koronos kernel, or actual VCHM chat/voice packet path. The crypto handshake is not persisted through Android Keystore/iOS Keychain/OS vault and the existing Engine transport does not yet encrypt traffic. The ICE checklist is not a live STUN connectivity-check socket adapter. TURN REST credential issuance and coturn compose configuration are in the upstream VoiceConnect repository; no relay service is deployed by this OS integration.

Do not claim production end-to-end encryption, full ICE/TURN, native Koronos integration or production communications acceptance from this source snapshot alone.


## Legacy plaintext compatibility policy

The shared settings model now defaults `allow_legacy_plaintext` to `false`, persists the value, and treats missing values in older settings files as `false`. This is a fail-closed migration default. The shared native-core currently contains no live Engine chat/voice packet path, so this setting is not evidence that the OS transport is encrypted or that its runtime enforces the policy. The owning runtime must enforce the flag at both transmit and receive boundaries before claiming secure messaging.
