# VNC server integration — Chimera II OS

**State: integration contract committed for review; native server/backend not yet production-ready.**

## Target placement

VNC is a per-session Kore service, started only after Aurora has a logged-in desktop session and a compositor capture/input provider. It is not a bootloader service and must not start in the installer or recovery environment unless an operator explicitly enables a separate recovery-console profile.

## Required implementation

- RFB 3.8 server with Raw encoding as the mandatory baseline; negotiate only encodings actually implemented.
- Capture the active Aurora output through a compositor-owned capture API. Do not read arbitrary GPU memory or expose privileged framebuffer mappings to an untrusted client.
- Inject keyboard/pointer events through Aurora's authenticated input-injection interface, with focus and seat policy enforced by the session.
- Support multiple displays through explicit display selection; report resize and pixel-format changes.
- Clipboard sharing is separately permissioned and disabled by default.
- Service lifecycle is owned by Kore and tied to the desktop session; stop on logout/lock unless the user has explicitly configured a locked-session policy.

## Security defaults

- Bind to loopback only by default.
- For remote access, require a TLS-protected RFB transport or an SSH tunnel; never expose unauthenticated RFB SecurityType None on a non-loopback interface.
- Require explicit per-user enablement and strong authentication for remote listeners. Store credentials as salted verifiers, never plaintext.
- Rate-limit authentication, cap client count and framebuffer dimensions, validate all RFB lengths/encodings, and close malformed sessions.
- No automatic firewall opening, UPnP, or port forwarding.
- Log start/stop, peer address, authentication outcome, and policy changes without logging passwords or clipboard contents.

## Service manifest contract

The adjacent `vnc-service.json` is declarative metadata only. It does not imply that the server binary, Aurora capture provider, input injection, TLS, or authentication have shipped. Kore must refuse activation until all required capabilities are registered and healthy.

## Acceptance gate

1. RFB 3.8 handshake and Raw framebuffer tests.
2. Loopback-only default and negative test for non-loopback unauthenticated binding.
3. TLS/authentication tests and malformed-message fuzzing.
4. Real Aurora capture, resize, multi-monitor, keyboard, pointer, and clipboard-permission tests.
5. Session lock/logout and service restart tests.
6. QEMU BIOS/UEFI boot plus real remote-client connection to a live graphical session.
