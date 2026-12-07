"""Contract tests for the NIC-first installer transaction and rollback journal."""
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "installer" / "nic_first_plan.py"
FIXTURE = ROOT / "tests" / "installer" / "fixtures" / "nic_first_inventory.json"

sys.path.insert(0, str(TOOL.parent))
import nic_first_plan as nic  # noqa: E402


def inventory():
    return nic.load_inventory(str(FIXTURE))


def good_plan():
    return nic.build_plan(inventory(), disk_selector="/dev/disk/by-id/ata-CHIMERA_TEST_TARGET")


def test_network_step_precedes_storage_and_plan_is_ready():
    plan = good_plan()
    ids = [step["id"] for step in plan["steps"]]
    assert plan["ready"] is True
    assert plan["errors"] == []
    assert ids.index("nic_inventory_and_firmware") < ids.index("disk_inventory") < ids.index("partition_table_write")
    assert plan["policy"]["nic_first"] is True
    assert plan["policy"]["planner_writes_no_disk"] is True
    assert plan["nics"][0]["driver"] == "e1000e"


def test_running_root_and_removable_are_refused():
    root = nic.build_plan(inventory(), disk_selector="/dev/disk/by-id/ata-RUNNING_ROOT")
    assert root["ready"] is False
    assert any("disk_is_running_root" in error for error in root["errors"])

    removable = nic.build_plan(inventory(), disk_selector="/dev/disk/by-id/usb-REMOVABLE")
    assert removable["ready"] is False
    assert any("disk_removable" in error for error in removable["errors"])

    allowed = nic.build_plan(
        inventory(),
        disk_selector="/dev/disk/by-id/usb-REMOVABLE",
        allow_removable=True,
    )
    assert allowed["ready"] is True


def test_missing_nic_requires_explicit_offline_mode():
    empty = inventory()
    empty["nics"] = []
    plan = nic.build_plan(empty, disk_selector="/dev/disk/by-id/ata-CHIMERA_TEST_TARGET")
    assert plan["ready"] is False
    assert any("nic_missing" in error for error in plan["errors"])
    offline = nic.build_plan(empty, disk_selector="/dev/disk/by-id/ata-CHIMERA_TEST_TARGET", offline=True)
    assert offline["ready"] is True
    assert offline["offline"] is True


def test_token_binds_network_disk_and_selection():
    plan = good_plan()
    token = plan["confirmation"]["token"]
    changed = inventory()
    changed["disks"][0]["serial"] = "DIFFERENT"
    other = nic.build_plan(changed, disk_selector="/dev/disk/by-id/ata-CHIMERA_TEST_TARGET")
    assert other["confirmation"]["token"] != token


def test_accept_requires_exact_unexpired_token_and_writes_no_disk():
    plan = good_plan()
    token = plan["confirmation"]["token"]
    journal = nic.accept_plan(plan, token)
    assert journal["schema"] == nic.JOURNAL_SCHEMA
    assert journal["status"] == "confirmed"
    assert journal["executed"] is False
    assert "No disk was modified" in journal["note"]
    nic.verify_journal(journal)

    try:
        nic.accept_plan(plan, "0" * 64)
    except nic.PlanError as error:
        assert "token" in str(error)
    else:
        raise AssertionError("wrong token accepted")

    expired = dict(plan)
    confirmation = dict(plan["confirmation"])
    confirmation["issued_at"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    expired["confirmation"] = confirmation
    try:
        nic.accept_plan(expired, token)
    except nic.PlanError as error:
        assert "expired" in str(error)
    else:
        raise AssertionError("expired token accepted")


def test_rollback_reverses_mutations_and_rejects_tampering():
    plan = good_plan()
    journal = nic.accept_plan(plan, plan["confirmation"]["token"])
    rollback = nic.build_rollback(journal)
    assert rollback["schema"] == nic.ROLLBACK_SCHEMA
    assert [step["id"] for step in rollback["steps"]] == [
        "bootloader_install",
        "base_install",
        "filesystem_create",
        "partition_table_write",
    ]
    assert rollback["status"] == "planned-not-executed"

    tampered = json.loads(json.dumps(journal))
    tampered["disk"]["serial"] = "TAMPERED"
    try:
        nic.build_rollback(tampered)
    except nic.PlanError as error:
        assert "checksum" in str(error)
    else:
        raise AssertionError("tampered journal accepted")


def test_cli_round_trip_writes_json(tmp_path):
    plan_path = tmp_path / "plan.json"
    journal_path = tmp_path / "journal.json"
    rollback_path = tmp_path / "rollback.json"
    result = subprocess.run(
        [sys.executable, str(TOOL), "plan", "--inventory", str(FIXTURE), "--disk", "/dev/disk/by-id/ata-CHIMERA_TEST_TARGET", "--out", str(plan_path)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    assert result.returncode == 0, result.stdout
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    token = plan["confirmation"]["token"]
    result = subprocess.run(
        [sys.executable, str(TOOL), "accept", "--plan", str(plan_path), "--token", token, "--out", str(journal_path)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    assert result.returncode == 0, result.stdout
    result = subprocess.run(
        [sys.executable, str(TOOL), "rollback", "--journal", str(journal_path), "--out", str(rollback_path)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    assert result.returncode == 0, result.stdout
    assert json.loads(rollback_path.read_text(encoding="utf-8"))["schema"] == nic.ROLLBACK_SCHEMA


def test_planner_never_calls_privileged_tools():
    source = TOOL.read_text(encoding="utf-8")
    for forbidden in ("os.system", "subprocess.run", "subprocess.Popen", "shutil.which(\"sgdisk\")"):
        assert forbidden not in source
