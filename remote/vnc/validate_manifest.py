#!/usr/bin/env python3
"""Validate the VNC service declaration and fail closed on unsafe defaults."""
import json
from pathlib import Path

p = Path(__file__).with_name("vnc-service.json")
data = json.loads(p.read_text(encoding="utf-8"))
assert data["protocol"] == "RFB" and data["protocol_version"] == "3.8"
assert data["default_enabled"] is False
assert data["default_bind"] in ("127.0.0.1", "::1", "localhost")
assert data["default_port"] == 5900
assert data["status"] == "integration-contract-only"
assert data["release_gate"].startswith("blocked-until-")
required = {
    "rfb-server", "compositor-frame-capture", "session-input-injection",
    "session-lifecycle", "authentication", "secure-transport"
}
assert required.issubset(set(data["required_capabilities"]))
for forbidden in (
    "unauthenticated-non-loopback-listener",
    "automatic-firewall-opening",
    "automatic-upnp",
    "plaintext-credential-storage",
):
    assert forbidden in data["forbidden"]
print("VNC manifest valid; unsafe remote exposure remains disabled.")
