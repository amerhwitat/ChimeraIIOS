"""Desktop icon artwork contract.

The desktop uses PNG tiles sliced from the two reference showcase sheets. Each
tile is named from an OCR label, never from a guess, and the slicer records the
source image hash, the label box and the output hash in `manifest.json`.

This test keeps the shipped files and the JS references honest:

* every manifest PNG exists and matches its recorded SHA-256;
* every `image: "assets/icons/sliced/..."` reference in the shell exists;
* every profile/app role in the manifest resolves to a shipped PNG;
* no tile is empty or the wrong size.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
ASSETS = REPO / "desktop" / "aurora-shell" / "assets"
SLICED = ASSETS / "icons" / "sliced"
MANIFEST = SLICED / "manifest.json"
SHELL = ASSETS / "shell.js"
REFERENCE = re.compile(r'image:\s*"(assets/icons/sliced/[^"]+)"')


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def manifest() -> dict:
    assert MANIFEST.is_file(), "run tools/assets/slice_desktop_icons.py first"
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["schema"] == "CHIMERA-DESKTOP-ICON-MANIFEST-1"
    return data


def test_manifest_tiles_match_recorded_hashes(manifest: dict) -> None:
    assert manifest["icons"], "manifest has no icons"
    for icon in manifest["icons"]:
        path = SLICED / icon["png"]
        assert path.is_file(), f"missing tile {icon['png']}"
        assert sha256(path) == icon["png_sha256"], f"hash drift for {icon['png']}"
        assert icon["label"].strip(), f"{icon['png']} has no label provenance"
        assert icon["source_sha256"], f"{icon['png']} has no source hash"


def test_tiles_are_transparent_square_tiles(manifest: dict) -> None:
    for icon in manifest["icons"]:
        with Image.open(SLICED / icon["png"]) as image:
            image = image.convert("RGBA")
            assert image.size == tuple(icon["png_size"]), icon["png"]
            assert image.width == image.height == 120, icon["png"]
            coverage = sum(value * count for value, count in enumerate(image.getchannel("A").histogram())) / 255
            assert coverage > 4000, f"{icon['png']} is nearly empty"
            assert image.getbbox() is not None, f"{icon['png']} is fully transparent"


def test_shell_references_shipped_tiles(manifest: dict) -> None:
    shipped = {icon["png"] for icon in manifest["icons"]}
    references = REFERENCE.findall(SHELL.read_text(encoding="utf-8"))
    assert references, "shell.js maps no sliced icon artwork"
    for reference in references:
        name = reference.rsplit("/", 1)[-1]
        assert name in shipped, f"shell references unshipped tile {reference}"
        assert (REPO / "desktop" / "aurora-shell" / reference).is_file(), reference


def test_manifest_roles_resolve(manifest: dict) -> None:
    roles = manifest["roles"]
    assert roles.get("apps"), "manifest has no app roles"
    assert roles.get("profiles"), "manifest has no profile roles"
    for section in ("apps", "profiles"):
        for role, entry in roles[section].items():
            assert (SLICED / entry["png"]).is_file(), f"{section}.{role} -> {entry['png']}"
            assert entry["label"].strip(), f"{section}.{role} has no label"


def test_every_desktop_icon_app_has_a_role_or_glyph(manifest: dict) -> None:
    """Mapped apps must resolve; unmapped icons intentionally keep their glyph."""
    shell = SHELL.read_text(encoding="utf-8")
    block = re.search(r"const DEFAULT_DESKTOP = \[(.*?)\n  \];", shell, re.S)
    assert block, "DEFAULT_DESKTOP block not found"
    apps = set(manifest["roles"]["apps"])
    for match in re.finditer(r'app:\s*"([^"]+)"(?:,\s*image:\s*"([^"]+)")?', block.group(1)):
        app, image = match.group(1), match.group(2)
        if image:
            assert app in apps, f"{app} ships artwork but has no manifest role"
            assert (REPO / "desktop" / "aurora-shell" / image).is_file(), image
