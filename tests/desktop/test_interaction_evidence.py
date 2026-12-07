"""Interaction evidence must not drift from the shipped shell.

`INTERACTION-EVIDENCE.json` is produced by driving the browser checkout with
real CDP pointer, wheel and key events. The recorded SHA-256 values bind that
run to the exact shell sources, so a later edit that is not re-verified fails
here instead of silently inheriting an old PASS.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHELL_DIR = ROOT / "desktop" / "aurora-shell"
EVIDENCE = SHELL_DIR / "INTERACTION-EVIDENCE.json"


def test_evidence_reports_all_checks_passed():
    record = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert record["all_checks_passed"] is True, record.get("checks")
    assert record["scope"].startswith("browser checkout")
    checks = record["checks"]
    for name in [
        "single_click_selects_without_opening",
        "double_click_opens_window",
        "triple_click_shows_properties",
        "ctrl_wheel_scales_icons",
        "icon_size_clamps_at_24",
        "named_view_large_is_96",
        "named_view_small_is_32",
        "opacity_control_is_live",
    ]:
        assert checks[name] is True, name


def test_evidence_hashes_match_shipped_shell_files():
    record = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert record["source_files"], "evidence must name its sources"
    for rel, meta in record["source_files"].items():
        target = SHELL_DIR / rel
        assert target.is_file(), rel
        assert hashlib.sha256(target.read_bytes()).hexdigest() == meta["sha256"], (
            f"INTERACTION-EVIDENCE.json is stale for {rel}; re-run the verifier"
        )


def test_evidence_screenshots_exist_and_match_hashes():
    record = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    for meta in record["screenshots"].values():
        target = SHELL_DIR / meta["path"]
        assert target.is_file(), meta["path"]
        assert target.stat().st_size == meta["bytes"]
        assert hashlib.sha256(target.read_bytes()).hexdigest() == meta["sha256"]
