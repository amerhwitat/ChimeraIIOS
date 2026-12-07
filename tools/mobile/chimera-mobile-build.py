#!/usr/bin/env python3
"""Device-aware Chimera II Mobile ROM/ISO builder and universal host scanner."""
import argparse,hashlib,json,shutil,subprocess,zipfile
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
PROFILES=ROOT/"mobile/device-profiles"; OUT=ROOT/"build/mobile"
AURORA_BUILDER=ROOT/"tools/aurora/build-visual-assets.sh"
ROM_DISCOVERY=ROOT/"tools/mobile/chimera-mobile-rom-discovery.py"
PORT_SCANNER=ROOT/"tools/mobile/chimera-device-port-scan.py"

def run(c, timeout=None):
    return subprocess.run(c,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)

def progress(percent,stage,en,ar):
    d=OUT/"aurora-progress"; d.mkdir(parents=True,exist_ok=True)
    (d/"state.json").write_text(json.dumps({"percent":percent,"stage":stage,"message_en":en,"message_ar":ar},ensure_ascii=False)+"\n")

def port_scan():
    if not PORT_SCANNER.exists(): raise SystemExit("universal port scanner is missing")
    q=run(["python3",str(PORT_SCANNER),"--json"],timeout=30)
    if q.returncode: raise SystemExit(q.stdout)
    data=json.loads(q.stdout)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"host-port-inventory.json").write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n")
    return data

def usb_scan():
    # Backward-compatible command now returns the complete host-port inventory.
    return port_scan()

def adb_targets():
    if not shutil.which("adb"): return []
    run(["adb","start-server"])
    q=run(["adb","devices","-l"])
    return [x.split()[0] for x in q.stdout.splitlines()[1:] if len(x.split())>=2 and x.split()[1]=="device"]

def detect_android(power_on=False, timeout=20):
    if not shutil.which("adb"): raise SystemExit("ADB is required to inspect Android hardware/software.")
    run(["adb","start-server"])
    if power_on and shutil.which("fastboot"):
        fp=run(["fastboot","devices"])
        if fp.stdout.strip():
            serial=fp.stdout.split()[0]
            run(["fastboot","-s",serial,"reboot"],timeout=timeout)
            run(["adb","wait-for-device"],timeout=timeout)
        else:
            run(["adb","wait-for-device"],timeout=timeout)
    ids=adb_targets()
    if len(ids)!=1:
        raise SystemExit(f"expected exactly one authorized Android device for build/flash, found {len(ids)}")
    s=ids[0]
    mp={
      "manufacturer":"ro.product.manufacturer","model":"ro.product.model","device":"ro.product.device",
      "product":"ro.product.name","board":"ro.product.board","platform":"ro.board.platform",
      "soc":"ro.soc.model","abi":"ro.product.cpu.abilist","android":"ro.build.version.release",
      "bootloader":"ro.bootloader","locked":"ro.boot.flash.locked","verifiedboot":"ro.boot.verifiedbootstate",
      "fingerprint":"ro.build.fingerprint","build_id":"ro.build.id","build_display":"ro.build.display.id",
      "security_patch":"ro.build.version.security_patch","incremental":"ro.build.version.incremental",
      "slot":"ro.boot.slot_suffix","vbmeta_device_state":"ro.boot.vbmeta.device_state"
    }
    props={k:run(["adb","-s",s,"shell","getprop",v]).stdout.strip() for k,v in mp.items()}
    a=props["abi"].lower()
    arch="aarch64" if "arm64" in a or "aarch64" in a else "armv7" if "armeabi" in a or "armv7" in a else "x86_64" if "x86_64" in a else "unknown"
    rom={k:props[k] for k in ("android","fingerprint","build_id","build_display","security_patch","incremental","slot","vbmeta_device_state")}
    return {"serial":s,"architecture":arch,"properties":props,"software":rom,"mode":"adb","power_wake_attempted":power_on}

def detect(power_on=False, timeout=20):
    inventory=port_scan()
    android=detect_android(power_on=power_on,timeout=timeout) if adb_targets() else None
    return {"host_ports":inventory,"android":android}

def discover_roms(t, download=False):
    if not ROM_DISCOVERY.exists(): raise SystemExit("ROM discovery engine is missing.")
    target=OUT/"detected-target.json"; OUT.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(t,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    cmd=[str(ROM_DISCOVERY),"--target",str(target)]
    if download: cmd.append("--download")
    q=run(["python3"]+cmd,timeout=300)
    if q.returncode: raise SystemExit(q.stdout)
    return json.loads(q.stdout.splitlines()[-1])

def profile_matches(p,t):
    # A profile without explicit manufacturer + model + device + architecture
    # is a template, never an exact device match.
    m=p.get("match")
    if not isinstance(m,dict): return False
    required=("manufacturer","model","device","architecture")
    if any(not str(m.get(k,"")).strip() for k in required): return False
    x=t.get("properties",{})
    pairs={"manufacturer":"manufacturer","model":"model","device":"device","product":"product","board":"board","platform":"platform","soc":"soc"}
    if str(m["architecture"]).lower()!=str(t.get("architecture","")).lower(): return False
    for k,v in pairs.items():
        expected=str(m.get(k,"")).strip()
        if expected and expected.casefold()!=str(x.get(v,"")).strip().casefold(): return False
    return True

def load(t):
    for f in sorted(PROFILES.glob("*.json")):
        try: p=json.loads(f.read_text(encoding="utf-8"))
        except Exception: continue
        if profile_matches(p,t): return p,f
    raise SystemExit("No exact Chimera device profile matches this phone. Generic SoC profiles are templates only; refusing ROM generation.")

def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1048576),b): h.update(b)
    return h.hexdigest()

def build(t,p,pf):
    OUT.joinpath("artifacts").mkdir(parents=True,exist_ok=True)
    s=OUT/"staging"/p["id"]; shutil.rmtree(s,ignore_errors=True); s.mkdir(parents=True)
    progress(5,"profile","Matching exact device profile","مطابقة ملف الجهاز")
    k=ROOT/"build/koronos/arm64/koronos.elf"
    if not k.exists(): raise SystemExit("ARM64 Koronos build missing: build the mobile kernel first.")
    progress(18,"kernel","Preparing ARM64 Koronos","تهيئة كورونوس ARM64"); shutil.copy2(k,s/"koronos.elf"); shutil.copy2(pf,s/"device-profile.json")
    aurora=s/"aurora"; aurora.mkdir(); progress(30,"aurora-media","Generating Aurora media","توليد وسائط Aurora")
    if not AURORA_BUILDER.exists(): raise SystemExit("Aurora visual asset builder is missing.")
    q=run([str(AURORA_BUILDER),str(aurora)])
    if q.returncode: raise SystemExit(q.stdout)
    progress(62,"splash","Embedding Init.mp4 and splash assets","دمج Init.mp4 ووسائط شاشة البدء")
    discovery=discover_roms(t,download=False)
    # This research payload is not a flashable OEM firmware image. A future
    # exact-device profile must supply vendor-authorized partition images and
    # matching hashes before the flash path can be enabled.
    flash=p.get("flash",{})
    flashable = (
        flash.get("method") == "fastboot-profiled"
        and flash.get("vendor_authorized") is True
        and flash.get("signature_verified") is True
        and bool(flash.get("authorization_reference"))
        and flash.get("rollback_index") is not None
        and bool(flash.get("partitions"))
        and all(
            str(item.get("partition", "")).lower() not in {"userdata", "metadata", "frp", "persist", "misc"}
            for item in flash.get("partitions", [])
        )
    )
    if flashable:
        for item in flash["partitions"]:
            image=Path(item.get("image","")).expanduser()
            expected=str(item.get("sha256","")).lower()
            if not image.is_file() or not expected or sha(image)!=expected:
                flashable=False
                break
    manifest={"schema":"CHM-MOBILE-ROM-3","profile":p["id"],"codename":p.get("codename",""),
              "generated_utc":datetime.now(timezone.utc).isoformat(),"policy":p.get("policy",{}),
              "payload_kind":"research-kernel-and-media-package","flashable":flashable,
              "flashability_reason":"Exact vendor-authorized partition images and SHA-256 values are not present." if not flashable else "Profile image hashes validated.",
              "rom_discovery":discovery,
              "aurora":{"init_video":"aurora/Init.mp4","progress_state":"aurora/progress/state.json",
                        "progress_stages":"aurora/progress/stages.json","progress_style":"aurora/progress/style.json",
                        "embedded":True}}
    (s/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n")
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    rom=OUT/"artifacts"/f"chimera-mobile-{p['id']}-{stamp}.zip"; iso=OUT/"artifacts"/f"chimera-mobile-{p['id']}-{stamp}.iso"
    progress(76,"package","Packaging device-specific ROM","تغليف ROM الخاص بالجهاز")
    with zipfile.ZipFile(rom,"w",zipfile.ZIP_DEFLATED) as z:
        for x in s.rglob("*"):
            if x.is_file(): z.write(x,x.relative_to(s))
    tool=shutil.which("xorriso") or shutil.which("genisoimage")
    if not tool: raise SystemExit("xorriso/genisoimage is required to generate a real installer ISO")
    c=[tool,"-as","mkisofs","-V","CHIMERA-MOBILE","-o",str(iso),str(s)] if Path(tool).name=="xorriso" else [tool,"-V","CHIMERA-MOBILE","-o",str(iso),str(s)]
    q=run(c)
    if q.returncode: raise SystemExit(q.stdout)
    progress(94,"verify","Verifying ROM and ISO","التحقق من ROM وISO")
    r={"profile":p,"target":t,"rom":str(rom),"iso":str(iso),"rom_sha256":sha(rom),"iso_sha256":sha(iso),
       "profile_file":str(pf),"flashable":flashable,"payload_kind":"research-kernel-and-media-package",
       "flashability_reason":manifest["flashability_reason"],
       "aurora":{"init_video":str(s/"aurora/Init.mp4"),"progress_state":str(s/"aurora/progress/state.json")}}
    (OUT/"last-build.json").write_text(json.dumps(r,indent=2,ensure_ascii=False)+"\n")
    progress(100,"ready","Research package ready — no OEM flash image","حزمة بحث جاهزة — لا توجد صورة تفليش OEM")
    return r

a=argparse.ArgumentParser()
a.add_argument("--detect",action="store_true"); a.add_argument("--usb-scan",action="store_true")
a.add_argument("--ports",action="store_true"); a.add_argument("--build",action="store_true")
a.add_argument("--discover-roms",action="store_true"); a.add_argument("--power-on",action="store_true")
x=a.parse_args()
if x.usb_scan or x.ports:
    print(json.dumps(port_scan(),indent=2,ensure_ascii=False)); raise SystemExit(0)
if x.detect:
    print(json.dumps(detect(power_on=x.power_on),indent=2,ensure_ascii=False)); raise SystemExit(0)
t=detect_android(power_on=x.power_on); p,pf=load(t)
if x.discover_roms:
    print(json.dumps({"target":t,"profile":p,"profile_file":str(pf),"rom_discovery":discover_roms(t,download=True)},indent=2,ensure_ascii=False))
elif x.build:
    print(json.dumps(build(t,p,pf),indent=2,ensure_ascii=False))
else:
    print(json.dumps({"target":t,"profile":p,"profile_file":str(pf)},indent=2,ensure_ascii=False))
