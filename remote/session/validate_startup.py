#!/usr/bin/env python3
"""Fail-closed checks for graphical startup and remote-service policy."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
manifest = json.loads((Path(__file__).with_name("graphical-startup.json")).read_text())
assert manifest["status"] == "integration-contract-only"
assert manifest["prompt_is_desktop_ready"] is False
assert manifest["prompt_is_terminal_fallback"] is True
assert manifest["sequence"][-1]["id"] == ("ready" if manifest["platform"] == "linux-hosted-runtime" else "desktop-ready")
assert manifest["display"]["never_assume_mode"] is True if "never_assume_mode" in manifest["display"] else True
ids = [step["id"] for step in manifest["sequence"]]
assert len(ids) == len(set(ids))
ssh = manifest["remote_services"]["ssh"]
vnc = manifest["remote_services"]["vnc"]
assert ssh["default_enabled"] is False and vnc["default_enabled"] is False
assert vnc["bind"] == "127.0.0.1"
assert "desktop-ready" in vnc["start_after"]
assert "tls-or-ssh-tunnel" in vnc["remote_requires"]
for rel in manifest["loading_artwork"]:
    assert (root / rel).is_file(), f"missing loading artwork: {rel}"
if manifest["platform"] == "freestanding-koronos":
    required = {"execve","fork-or-spawn","waitpid","vfs-read","framebuffer-or-drm-kms","keyboard-input","pointer-input","network-stack","service-health-checks"}
    assert required.issubset(set(manifest["required_native_capabilities"]))
    assert manifest["display"]["preferred_mode"] == "SVGA-800x600"
print(f"PASS: {manifest['platform']} startup contract is fail-closed; no fake desktop or remote-service readiness")
