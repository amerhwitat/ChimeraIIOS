#!/usr/bin/env python3
import importlib.util, json, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("koronos_bundle",ROOT/"tools/koronos/build_userspace_bundle.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
manifest=mod.build(None)
assert manifest["commands"]["linux_bash_catalogue_count"] >= 250
assert manifest["arabic_aliases"]["count"] >= 100
assert manifest["isa"]["architecture_count"] >= 50
assert manifest["isa"]["instruction_form_count"] > 0
assert manifest["script_runtimes"]["source_inventory_count"] > 0
assert all(row["status"].startswith("source-present;") for row in manifest["script_runtimes"]["source_inventory"])
assert {x["id"] for x in manifest["desktops"]["profiles"]} >= {"aurora","marine","freexp","freewin11"}
assert len(manifest["desktops"]["profiles"]) == 4
assert all(x["status"] != "implemented" for x in manifest["commands"]["rows"] if x["name"] not in {"pwd","echo","ls","cp","mv","touch","mkdir","rm","cat","clear","whoami","hostname","date","true","false"})
with tempfile.TemporaryDirectory() as tmp:
    mod.build(Path(tmp))
    base=Path(tmp)
    assert (base/"usr/share/koronos/koronos-userspace-integration.json").is_file()
    assert (base/"usr/share/koronos/commands/script-provider-ledger.json").is_file()
    alias=(base/"etc/profile.d/koronos-arabic-aliases.sh").read_text(encoding="utf-8")
    assert 'CHIMERA_ARABIC_COMMANDS' in alias and 'alias ' in alias and 'عرض' in alias
    packaged=json.loads((base/"usr/share/koronos/koronos-userspace-integration.json").read_text(encoding="utf-8"))
    assert packaged["targets"]["LinuxKoronos"]["status"] == "host-kernel-services;not-freestanding"
print("Koronos userspace integration bundle tests passed")
