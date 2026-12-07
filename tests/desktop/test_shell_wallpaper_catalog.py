"""Aurora shell wallpaper catalog contract.

The shell fetches `wallpapers/index.json` relative to its own page. In a browser
checkout that resolves to the repository root, so the catalog and every image it
names must be shipped here. This keeps the wallpaper picker populated without a
network request and catches a dead swatch before it ships.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SHELL_DIR = REPO / "desktop" / "aurora-shell"
CATALOG = REPO / "wallpapers" / "index.json"


def test_shell_candidate_resolves_to_shipped_catalog() -> None:
    # shell.js probes ../../wallpapers/index.json first in a browser checkout.
    assert (SHELL_DIR / "../../wallpapers/index.json").resolve() == CATALOG.resolve()
    assert CATALOG.is_file(), "wallpaper catalog missing"


def test_catalog_entries_are_unique_and_shipped() -> None:
    entries = json.loads(CATALOG.read_text(encoding="utf-8"))
    assert isinstance(entries, list) and len(entries) >= 20
    ids = [entry["id"] for entry in entries]
    assert len(ids) == len(set(ids)), "duplicate wallpaper ids"
    assert "aurora" in ids
    for entry in entries:
        assert entry["name"].strip()
        relative = entry.get("file") or entry.get("url")
        assert relative, entry
        assert not relative.startswith(("http://", "https://", "file:")), relative
        assert (CATALOG.parent / relative).resolve().is_file(), f"{entry['id']} -> {relative}"
