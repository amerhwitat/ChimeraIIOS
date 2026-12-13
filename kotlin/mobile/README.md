# Chimera II OS · Koronos Mobile (Android)

Kotlin Android client for the Koronos mobile boundary. Version **0.4.0** replaces the earlier
placeholder screen with an opt-in network console. It is separate from the native C/C++/ASM
computer edition and from the `Mobile Microkernel` source tree.

Nothing in this app scans, connects, publishes your address, or opens a microphone on launch.
Every network action requires a tap, and VoiceConnect additionally requires an operator `wss://`
URL, an approved peer node, configured ICE, and an explicit confirmation dialog.

## Screens

| Screen | What it does | Guardrails |
| --- | --- | --- |
| **Home** | Device/network summary, quick actions, redacted log | Log is bounded and credential-redacted |
| **Network** | Public-address discovery + local interface list | Only HTTPS endpoints from Settings; stops at first valid answer |
| **Diagnose** | DNS / TCP / HTTPS reachability probes | DNS is compared across the system resolver, `1.1.1.1` and `8.8.8.8` |
| **Search** | DuckDuckGo Instant Answer / Wikipedia OpenSearch | Results open in the browser; only HTTPS links are opened |
| **Peers** | Opt-in peer directory listing | Disabled by default; directory only, never dials a peer |
| **Voice** | WebRTC self-test and operator VoiceConnect | `wss://` only, approved-node check, explicit confirm, never auto-starts |
| **Settings** | Endpoints, probes, proxy, discovery, VoiceConnect, logging | Validated on save; proxy is app-level, not a VPN |

## ISP-blocking caveat

The Diagnose screen reports *evidence*, not a verdict. A failing direct path with a working proxy
is consistent with local filtering, but only a comparison across a second network (or an
independently operated vantage point) can attribute the failure to an ISP. The app says exactly
that in its summary instead of claiming "your ISP is blocking X".

## VoiceConnect

VoiceConnect is a real browser `RTCPeerConnection` running inside an Android `WebView`, driven by a
local asset page (`app/src/main/assets/voiceconnect.html`). It is **not** the LAN-P2P
`app.voiceconnect.p2p` prototype.

- Operator signalling must be `wss://`. `ws://`, `https://`, URLs with embedded credentials or a
  fragment are rejected in both Kotlin (`VoicePolicy`) and JavaScript (defence in depth).
- The page sends a `join` frame, then checks the operator-announced peer node against the approved
  node. A mismatch stops the session before any media is added.
- Microphone capture starts only after the confirmation dialog and the Android runtime permission.
- **Self-test** creates two local `RTCPeerConnection`s and a `DataChannel`, and performs a real
  message round-trip. It uses no ICE servers, contacts no operator, and never opens the microphone.

The signalling frame format the page expects is a minimal, documented protocol
(`koronos-signal-v1`: `join` → `peer`/`joined` → `offer`/`answer`/`ice`). **It has not been
interoperated against a real operator server**; the local self-test only proves the WebRTC stack.

## Proxy vs VPN

This build ships an **app-level HTTP/SOCKS proxy** for its own requests. It is **not** a system VPN.
A real `VpnService` implementation needs a userspace TCP/IP stack (for example a tun2socks-style
tunnel) and is deliberately not faked here. Authenticated SOCKS is refused; use an authenticated
HTTP proxy. SOCKS handling depends on the platform HTTP stack and is best-effort.

## Building

The host used for this build has little free RAM, so the verified path is a direct build-tools
pipeline without Gradle daemons:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File build-apk.ps1
```

It requires:

- Android SDK with platform 36, build-tools 36.0.0 (`aapt2`, `d8`, `zipalign`, `apksigner`)
- Kotlin compiler 2.4.21 at `%LOCALAPPDATA%\kotlin-compiler-2.4.21`
- `json.jar` (org.json) at `%LOCALAPPDATA%\Temp\opencode\jvm-libs\json.jar` for the JVM self-test
- Node.js (optional) for the VoiceConnect page check
- A JDK on `PATH` (used for `jar`, `keytool` and to run `d8`/`apksigner`)

Outputs land in `build/manual/`: the signed debug APK, `classes.dex`, and `BUILD-EVIDENCE.txt`.

The Gradle files are kept for IDE use but are **not** the verified build path on this host.

## Verification performed

`build-apk.ps1` runs, and fails the build on any of:

1. **JVM self-test** (`app/src/test/.../CoreSelfTest.kt`) — hashing, URL/probe/ICE/identifier
   policy, redaction, connectivity assessment, public-address/search/discovery parsing, VoiceConnect
   validation, non-TLS refusal, settings validation, log bounds. No Android, no network.
2. **VoiceConnect page check** (`tools/check-voice-js.js`) — a Node harness with stubbed
   `document`/`RTCPeerConnection`/`WebSocket` that proves: nothing connects on load, `ws://` is
   refused, a valid start opens the exact `wss://` URL and sends the approved-node `join`, a
   mismatched announced peer is rejected, and the self-test DataChannel round-trip reports success.
   This does **not** exercise real WebRTC or a real network.
3. **APK structure** — `aapt2 dump badging` (package/minSdk/targetSdk), `apksigner verify`
   (v2/v3), required entries (`AndroidManifest.xml`, `classes.dex`, `resources.arsc`,
   `assets/voiceconnect.html`), and `dexdump` confirmation that the app classes are in the dex.

## Not verified (no device, no server)

- Installation and launch on a physical Android device — none was attached.
- Runtime public-IP lookup, diagnostics, search, proxy and discovery on a real network.
- The WebRTC self-test and VoiceConnect inside an actual Android WebView.
- VoiceConnect against a real operator `wss://` server (no server or ICE/TURN credentials).
- System-wide VPN (not implemented).
- A production release build, production signing, or a signed production acceptance record.

These are stated as unverified rather than claimed as working.

## Architecture notes

- `CoreLogic.kt` — pure policy/parsing (no `android.*`), shared with the JVM self-test.
- `HttpEngine.kt` — HTTPS-only HTTP client with proxy support and TLS-aware errors.
- `PublicAddress.kt`, `Diagnostics.kt`, `SearchService.kt`, `Discovery.kt` — feature engines.
- `VoicePolicy.kt` — VoiceConnect validation and JS config serialisation.
- `SettingsSnapshot.kt` / `AppSettings.kt` — validated settings value object + SharedPreferences.
- `LogBus.kt` — bounded, redacted in-memory log.
- `MainActivity.kt` — tabbed console UI.
- `VoiceConnectActivity.kt` — owner-confirmed WebView host for `voiceconnect.html`.

This is an application layer, not a replacement for the bootloader, kernel, or native
hardware-facing code. No OEM authorization, bootloader unlock, verified-boot or FRP bypass is
implemented or intended.
