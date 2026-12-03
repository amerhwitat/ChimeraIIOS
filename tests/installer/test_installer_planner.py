import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/'installer/chimera_installer.py'
def test_planner_emits_schema(tmp_path):
    out=tmp_path/'plan.json'
    subprocess.run([sys.executable,str(SCRIPT),'--edition','desktop','--output',str(out)],check=True)
    data=json.loads(out.read_text())
    assert data['schema']=='CHIMERA-INSTALL-PLAN-1'
    assert data['selection']['edition']=='desktop'
    assert data['selection']['disk_policy'].startswith('never')


def test_planner_has_network_first_review_transaction(tmp_path):
    out = tmp_path / "plan.json"
    subprocess.run([
        sys.executable, str(SCRIPT), "--edition", "desktop",
        "--install-mode", "dual", "--output", str(out)
    ], check=True)
    data = json.loads(out.read_text())
    steps = data["workflow"]
    assert steps[0]["id"] == "network"
    assert steps[1]["id"] == "source"
    assert steps[-1]["id"] == "summary"
    assert data["selection"]["install_mode"] == "dual"
    assert data["review_transaction"]["state"] == "awaiting-review"
    assert data["review_transaction"]["destructive_operations_enabled"] is False
    assert data["review_transaction"]["requires_bootloader_backup_and_restore_plan"] is True
    assert data["storage"]["formatting_enabled"] is False


def test_single_and_multi_install_modes_are_explicit(tmp_path):
    for mode in ("single", "dual", "multi", "preserve"):
        out = tmp_path / f"{mode}.json"
        subprocess.run([
            sys.executable, str(SCRIPT), "--edition", "desktop",
            "--install-mode", mode, "--output", str(out)
        ], check=True)
        data = json.loads(out.read_text())
        assert data["selection"]["install_mode"] == mode
        assert data["review_transaction"]["summary_required"] is True
