import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_arabic_launcher_builder_creates_executable_utf8_wrappers(tmp_path):
    script = ROOT / "tools/i18n/build_arabic_commands.py"
    subprocess.run(
        [sys.executable, str(script), "--destdir", str(tmp_path)],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    launcher = tmp_path / "usr/bin/عرض"
    assert launcher.is_file() and os.access(launcher, os.X_OK)
    content = launcher.read_text(encoding="utf-8")
    assert content.startswith("#!/bin/sh\n")
    assert 'exec ls "$@"' in content
    assert "--color=auto" not in content  # The registry maps عرض to plain ls.


def test_every_registered_alias_has_an_executable_utf8_launcher(tmp_path):
    registry = json.loads(
        (ROOT / "config/i18n/arabic-command-aliases.json").read_text(encoding="utf-8")
    )
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/i18n/build_arabic_commands.py"),
            "--destdir",
            str(tmp_path),
        ],
        check=True,
    )
    for item in registry["aliases"]:
        launcher = tmp_path / "usr/bin" / item["name"]
        assert launcher.is_file(), item["name"]
        assert os.access(launcher, os.X_OK), item["name"]
        assert launcher.read_bytes().decode("utf-8").startswith("#!/bin/sh\n")


def test_registry_has_no_non_allowlisted_commands_and_declares_utf8():
    data = json.loads(
        (ROOT / "config/i18n/arabic-command-aliases.json").read_text(encoding="utf-8")
    )
    allowed = {
        "ls", "find", "cp", "mv", "rm", "mkdir", "pwd", "grep", "ps",
        "free", "ip", "printf", "touch", "cat", "head", "tail", "wc", "sort",
        "date", "id", "whoami", "hostname", "df", "lsblk", "ss", "ping", "tar",
    }
    import shlex

    assert data["encoding"] == "UTF-8"
    assert data["opt_in"] == "CHIMERA_ARABIC_COMMANDS=1"
    assert all(shlex.split(item["command"])[0] in allowed for item in data["aliases"])
