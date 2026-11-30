import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def test_shell_registry_and_binary_manifest_are_explicit_about_maturity():
    registry = load("aurora/shells/registry.json")
    manifest = load("aurora/shells/binary-manifest.json")
    profiles = load("userland/shell/shell_profiles.json")
    adapters = load("system/terminal/shell_adapters.json")["adapters"]

    entries = {item["id"]: item for item in registry["entries"]}
    required = {
        "sh", "bash", "dash", "ash", "zsh", "ksh", "mksh", "oksh",
        "csh", "tcsh", "fish", "yash", "elvish", "nu", "xonsh",
        "pwsh", "cmd",
    }
    assert required <= entries.keys()
    assert required <= manifest["shells"].keys()
    assert required <= adapters.keys()
    assert required <= {item["id"] for item in profiles["profiles"]}

    for item in entries.values():
        assert item["support_state"]
        assert item["platforms"]
        assert manifest["shells"][item["id"]]["verified_artifact"] is False

    assert adapters["cmd"]["argv"][0] == "/usr/bin/chimera-cmd"
    assert adapters["pwsh"]["argv"][0] == "/usr/bin/pwsh"
    assert "cmd.exe" not in " ".join(adapters["cmd"]["argv"])
    assert "powershell.exe" not in " ".join(adapters["powershell"]["argv"])


def test_terminal_registry_marks_native_port_and_nonredistributable_apps():
    registry = load("aurora/terminals/registry.json")
    manifest = load("aurora/terminals/binary-manifest.json")
    entries = {item["id"]: item for item in registry["entries"]}

    for required in ("alacritty", "wezterm", "rio", "windows-terminal",
                     "iterm2", "apple-terminal", "tabby", "hyper",
                     "tmux", "screen", "zellij"):
        assert required in entries
    assert set(entries) <= set(manifest["terminals"])
    for item in entries.values():
        assert item["support_state"]
        assert item["platforms"]
        assert manifest["terminals"][item["id"]]["verified_artifact"] is False
    assert entries["apple-terminal"]["support_state"] == "catalog-only-do-not-redistribute"
    assert manifest["terminals"]["apple-terminal"]["verified_artifact"] is False
    assert manifest["terminals"]["windows-terminal"]["verified_artifact"] is False


def test_launcher_lists_shells_and_does_not_fallback_to_host_shell():
    launcher = ROOT / "aurora/shells/launch-shell.sh"
    result = subprocess.run(
        ["bash", str(launcher), "--list"],
        check=True, capture_output=True, text=True,
    )
    names = set(result.stdout.split())
    assert {"sh", "bash", "zsh", "fish", "nu", "pwsh", "cmd"} <= names

    source = launcher.read_text(encoding="utf-8")
    assert 'bin="/usr/bin/chimera-cmd"' in source
    assert 'bin="/usr/bin/pwsh"' in source
    assert 'exec "$bin"' in source
    assert "Unknown Chimera shell" in source


def test_importer_stages_profiles_and_adapter_registry():
    source = (ROOT / "scripts/import-aurora-shell-suite.sh").read_text(encoding="utf-8")
    assert "shell_profiles.json" in source
    assert "shell_adapters.json" in source
    hook = (ROOT / "scripts/chimera-iso-terminal-shell-hook.sh").read_text(encoding="utf-8")
    assert 'usr/bin/chimera-shell-launch' in hook


def test_terminal_desktop_entries_are_only_created_for_staged_binaries():
    source = (ROOT / "aurora/terminals/install-desktop-entries.sh").read_text(encoding="utf-8")
    assert 'find_binary "$bin"' in source
    assert 'target binary missing' in source
