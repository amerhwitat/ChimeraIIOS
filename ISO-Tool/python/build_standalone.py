#!/usr/bin/env python3
"""Build a platform-native standalone Chimera ISO-Tool executable with PyInstaller.

Run from any directory:
  python ISO-Tool/python/build_standalone.py

The resulting executable is a packaging artifact, not proof that a generated ISO
boots. ISO creation and BIOS/UEFI verification remain separate acceptance gates.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ENTRY = HERE / "launch_gui.py"
NAME = "ChimeraISO-Tool"


def main() -> int:
    if not ENTRY.is_file():
        raise SystemExit(f"Missing GUI entry point: {ENTRY}")
    if importlib.util.find_spec("PyInstaller") is None:
        raise SystemExit("PyInstaller is required: python -m pip install -r ISO-Tool/python/requirements-standalone.txt")

    datas = []
    for source, destination in (
        (REPO / "ISO-Tool" / "engine", "ISO-Tool/engine"),
        (REPO / "ISO-Tool" / "boot", "ISO-Tool/boot"),
        (REPO / "ISO-Tool" / "tools", "ISO-Tool/tools"),
        (REPO / "ISO-Tool" / "docs", "ISO-Tool/docs"),
    ):
        if source.exists():
            separator = ";" if os.name == "nt" else ":"
            datas.extend(["--add-data", f"{source}{separator}{destination}"])

    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", NAME,
        "--paths", str(HERE),
        "--collect-submodules", "iso_tool",
        "--collect-data", "iso_tool",
        *datas,
        str(ENTRY),
    ]
    subprocess.run(command, cwd=REPO, check=True)
    suffix = ".exe" if os.name == "nt" else ""
    artifact = REPO / "dist" / f"{NAME}{suffix}"
    if not artifact.is_file() or artifact.stat().st_size == 0:
        raise SystemExit(f"PyInstaller did not produce a non-empty executable: {artifact}")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    checksum = artifact.with_name(artifact.name + ".sha256")
    checksum.write_text(f"{digest}  {artifact.name}\\n", encoding="ascii")
    print(f"Standalone ISO-Tool executable: {artifact}")
    print(f"SHA-256: {digest}")
    print("Note: this validates packaging only; run image validation and BIOS/UEFI boot tests separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
