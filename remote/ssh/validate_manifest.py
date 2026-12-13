#!/usr/bin/env python3
"""Validate SSH service is opt-in and fails closed."""
import json
from pathlib import Path

data = json.loads(Path(__file__).with_name("sshd-service.json").read_text())
assert data["default_enabled"] is False
assert data["default_bind"] == "127.0.0.1"
assert data["default_port"] == 22
assert data["status"] == "integration-contract-only"
assert {"network-ready","security-policy-ready","host-keys-ready","authentication-ready"}.issubset(data["start_after"])
assert {"root-password-login","empty-password-login","automatic-firewall-opening","automatic-upnp"}.issubset(data["forbidden"])
assert "public-key-authentication" in data["remote_access_requires"]
print("PASS: SSH manifest is opt-in, loopback-only by default, and fail-closed")
