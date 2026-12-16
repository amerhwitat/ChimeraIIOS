#!/usr/bin/env bash
# Static + behavioural contract for the NIC-first installation planner.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

bash -n installer/gui/aurora-installer.sh
python3 -m py_compile tools/installer/nic_first_plan.py

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

python3 tools/installer/nic_first_plan.py plan \
  --inventory tests/installer/fixtures/nic_first_inventory.json \
  --disk /dev/disk/by-id/ata-CHIMERA_TEST_TARGET \
  --out "$TMP/plan.json" >/dev/null

python3 -c '
import json, sys
plan = json.load(open(sys.argv[1], encoding="utf-8"))
assert plan["schema"] == "CHIMERA-NIC-FIRST-PLAN-1", plan.get("schema")
assert plan["ready"] is True, plan.get("errors")
steps = [step["id"] for step in plan["steps"]]
assert steps.index("nic_inventory_and_firmware") < steps.index("disk_inventory") < steps.index("partition_table_write")
assert plan["policy"]["planner_writes_no_disk"] is True
assert len(plan["confirmation"]["token"]) == 64
print("NIC-first plan ordering and confirmation token verified")
' "$TMP/plan.json"

TOKEN="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1],encoding="utf-8"))["confirmation"]["token"])' "$TMP/plan.json")"

python3 tools/installer/nic_first_plan.py accept \
  --plan "$TMP/plan.json" --token "$TOKEN" --out "$TMP/journal.json" >/dev/null

python3 tools/installer/nic_first_plan.py rollback \
  --journal "$TMP/journal.json" --out "$TMP/rollback.json" >/dev/null

python3 -c '
import json, sys
journal = json.load(open(sys.argv[1], encoding="utf-8"))
rollback = json.load(open(sys.argv[2], encoding="utf-8"))
assert journal["schema"] == "CHIMERA-INSTALL-JOURNAL-1"
assert journal["status"] == "confirmed"
assert journal["executed"] is False
assert rollback["schema"] == "CHIMERA-ROLLBACK-PLAN-1"
assert rollback["status"] == "planned-not-executed"
print("Journal and rollback plan verified without disk writes")
' "$TMP/journal.json" "$TMP/rollback.json"
