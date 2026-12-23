#!/usr/bin/env python3
"""Validate the machine-readable OS feature scaffold without claiming implementation."""
from __future__ import annotations
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CANDIDATES = sorted((ROOT / "engineering").glob("feature-scaffold-manifest-*.json"))
REQUIRED = {"schema_version", "os", "execution_model", "scope_note", "feature_contracts", "required_evidence", "status_vocabulary", "non_claims"}
VALID = {"not_started", "scaffolded_contract_not_implementation", "implemented_unverified", "build_verified", "runtime_verified", "hardware_verified", "blocked_external_dependency"}

def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)

def main() -> None:
    if not CANDIDATES:
        fail("no feature-scaffold manifest found")
    for path in CANDIDATES:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            fail(f"{path}: {exc}")
        missing = REQUIRED - data.keys()
        if missing:
            fail(f"{path}: missing keys {sorted(missing)}")
        if data["schema_version"] != 1 or not data["os"] or not data["execution_model"]:
            fail(f"{path}: invalid version or OS execution boundary")
        contracts = data["feature_contracts"]
        if len(contracts) < 15:
            fail(f"{path}: expected at least 15 feature contracts, found {len(contracts)}")
        ids = [item.get("id") for item in contracts]
        if None in ids or len(ids) != len(set(ids)):
            fail(f"{path}: missing or duplicate feature IDs")
        for item in contracts:
            if not item.get("scope") or not item.get("acceptance"):
                fail(f"{path}: {item.get('id')} needs scope and acceptance evidence")
            if item.get("status") not in VALID:
                fail(f"{path}: {item.get('id')} has unknown status {item.get('status')!r}")
        if not data["required_evidence"] or not data["non_claims"]:
            fail(f"{path}: acceptance evidence and non-claims must be explicit")
        print(f"PASS: {path.relative_to(ROOT)} ({len(contracts)} contracts; metadata only)")
    print("Feature scaffold metadata is valid. This check does not test subsystem implementation.")

if __name__ == "__main__":
    main()
