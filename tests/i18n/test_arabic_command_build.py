import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def test_arabic_launcher_builder_creates_executable_utf8_wrappers(tmp_path):
    script = ROOT / "tools/i18n/build_arabic_commands.py"
    subprocess.run([sys.executable, str(script), "--destdir", str(tmp_path)], check=True)
    launcher = tmp_path / "usr/bin/عرض"
    assert launcher.exists() and os.access(launcher, os.X_OK)
    text = launcher.read_text(encoding="utf-8")
    assert 'exec ls --color=auto "$@"' in text

def test_registry_has_no_non_allowlisted_commands():
    data = json.loads((ROOT / "config/i18n/arabic-command-aliases.json").read_text(encoding="utf-8"))
    allowed = {"ls", "find", "cp", "mv", "rm", "mkdir", "pwd", "grep", "ps", "free", "ip", "printf"}
    import shlex
    assert all(shlex.split(x["command"])[0] in allowed for x in data["aliases"])
