#!/usr/bin/env python3
"""Chimera II OS adaptive installer/orchestrator.

Inventory-first, dry-run by default. It detects firmware, CPU, memory, disks,
network, GPUs, virtualization and existing OS/boot entries, then emits a
reviewable installation plan. Destructive disk operations require --apply and
explicit confirmation; no remote code is executed.
"""
from __future__ import annotations
import argparse, json, os, platform, plistlib, shutil, subprocess, sys, uuid
from pathlib import Path
from datetime import datetime, timezone

EDITIONS = {
    "desktop": {"purpose":"Aurora Wayland Glass workstation", "arch":["x86_64","arm64"], "uefi":True},
    "server": {"purpose":"routing, services, storage and compute", "arch":["x86_64","arm64","riscv64"], "uefi":True},
    "mobile": {"purpose":"mobile hardware profile", "arch":["arm64"], "uefi":True},
    "edge": {"purpose":"edge/network/AI node", "arch":["x86_64","arm64","riscv64"], "uefi":True},
    "iot": {"purpose":"constrained embedded/IoT node", "arch":["arm64","riscv64"], "uefi":False},
    "cvel": {"purpose":"virtualized CVEL/experimental edition", "arch":["x86_64","arm64","riscv64"], "uefi":True},
}

def run(cmd):
    try:
        p=subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=4)
        return p.stdout.strip()
    except Exception:
        return ""

def parse_macos_diskutil_plist(payload):
    """Convert diskutil list -plist output into a JSON-friendly disk/partition tree."""
    try:
        document = plistlib.loads(payload)
    except Exception:
        return []
    disks = []
    for item in document.get("AllDisksAndPartitions", []):
        if not isinstance(item, dict):
            continue
        disk = {"device": item.get("DeviceIdentifier"), "path": item.get("DeviceNode"),
                "size": item.get("Size"), "content": item.get("Content"), "partitions": []}
        for part in item.get("Partitions", []):
            if isinstance(part, dict):
                disk["partitions"].append({
                    "device": part.get("DeviceIdentifier"), "path": part.get("DeviceNode"),
                    "size": part.get("Size"), "content": part.get("Content"),
                    "volume_name": part.get("VolumeName"), "volume_uuid": part.get("VolumeUUID"),
                    "partition_uuid": part.get("PartitionUUID")})
        disks.append(disk)
    return disks


def inventory_macos_disks():
    if not shutil.which("diskutil"):
        return []
    raw = run(["diskutil", "list", "-plist"])
    disks = parse_macos_diskutil_plist(raw.encode("utf-8")) if raw else []
    for disk in disks:
        device_path = disk.get("path")
        if not device_path:
            continue
        info_raw = run(["diskutil", "info", "-plist", device_path])
        try:
            info = plistlib.loads(info_raw.encode("utf-8")) if info_raw else {}
        except Exception:
            info = {}
        disk.update({
            "model": info.get("MediaName") or info.get("DeviceIdentifier") or disk.get("device"),
            "BusType": info.get("DeviceProtocol") or "unknown",
            "MediaType": "SSD" if info.get("SolidState") is True else ("HDD" if info.get("SolidState") is False else "unknown"),
            "SMARTStatus": info.get("SMARTStatus") or "not-reported",
            "Internal": info.get("Internal"),
            "IsBoot": info.get("Bootable") is True,
        })
    return disks


def build_storage_candidates(disks, sysname="linux"):
    """Rank disks without changing them; system/boot media are never overwrite recommendations."""
    candidates = []
    for disk in disks if isinstance(disks, list) else []:
        if not isinstance(disk, dict) or str(disk.get("type", "")).lower() == "part":
            continue
        model = str(disk.get("model") or disk.get("FriendlyName") or disk.get("MediaName") or "Unknown model").strip()
        transport = str(disk.get("tran") or disk.get("BusType") or disk.get("DeviceProtocol") or "unknown").strip()
        media = str(disk.get("media_type") or disk.get("MediaType") or "unknown").lower()
        rota = str(disk.get("rota", "")).lower()
        mountpoints = []
        def collect_mountpoints(item):
            if not isinstance(item, dict):
                return
            value = item.get("mountpoints") or item.get("mountpoint") or []
            if isinstance(value, str):
                mountpoints.append(value)
            elif isinstance(value, list):
                mountpoints.extend(str(v) for v in value if v)
            for child in item.get("children") or []:
                collect_mountpoints(child)
        collect_mountpoints(disk)
        normalized_mounts = {m.rstrip("/") or "/" for m in mountpoints}
        is_boot = bool(disk.get("IsBoot") or any(m in {"/boot", "/boot/efi", "/efi"} for m in normalized_mounts))
        is_system = bool(disk.get("IsSystem") or "/" in normalized_mounts)
        mounted_partitions = []
        for partition in disk.get("Partitions") or disk.get("partitions") or []:
            if not isinstance(partition, dict):
                continue
            if partition.get("DriveLetter") or partition.get("AccessPaths") or partition.get("mount_point") or partition.get("MountPoint"):
                mounted_partitions.append(partition)
        is_mounted = bool(normalized_mounts or mounted_partitions)
        if transport.lower() == "nvme" or "nvme" in model.lower() or "nvme" in media:
            medium = "nvme"
        elif "ssd" in media or rota in {"0", "false"}:
            medium = "ssd"
        elif "hdd" in media or rota in {"1", "true"}:
            medium = "hdd"
        else:
            medium = "unknown"
        media_rank = {"nvme": 0, "ssd": 1, "hdd": 2, "unknown": 3}[medium]
        protected = is_boot or is_system or is_mounted
        if is_boot or is_system:
            recommendation = "preserve existing boot/system disk; never overwrite automatically"
        elif is_mounted:
            recommendation = "mounted data disk; review and unmount explicitly before any destructive operation"
        elif medium == "nvme":
            recommendation = "preferred install candidate when capacity and health are suitable"
        elif medium == "ssd":
            recommendation = "recommended install candidate when capacity and health are suitable"
        elif medium == "hdd":
            recommendation = "usable install candidate; slower than SSD/NVMe"
        else:
            recommendation = "manual media identification required before install"
        candidates.append({
            "device": disk.get("path") or disk.get("DeviceNode") or disk.get("device") or disk.get("name") or disk.get("Number") or "unknown",
            "model": model,
            "serial": disk.get("serial") or disk.get("SerialNumber") or "not-reported",
            "transport": transport,
            "medium": medium,
            "size": disk.get("size") or disk.get("Size"),
            "health": disk.get("SMARTStatus") or disk.get("HealthStatus") or "not-queried",
            "is_boot": is_boot,
            "is_system": is_system,
            "is_mounted": is_mounted,
            "safe_to_overwrite": not protected,
            "recommendation": recommendation,
            "recommendation_rank": media_rank + (100 if protected else 0),
        })
    candidates.sort(key=lambda item: (item["recommendation_rank"], str(item["device"])))
    return candidates


def discover_boot_managers(sysname):
    """Report firmware boot entries without modifying NVRAM or boot sectors."""
    if sysname == "linux" and shutil.which("efibootmgr"):
        return {"source": "efibootmgr -v", "entries": run(["efibootmgr", "-v"]).splitlines()}
    if sysname == "windows":
        ps = shutil.which("powershell") or shutil.which("pwsh")
        if ps:
            raw = run([ps, "-NoProfile", "-Command", "bcdedit /enum firmware"])
            return {"source": "bcdedit /enum firmware", "entries": raw.splitlines()}
    if sysname == "darwin" and shutil.which("bless"):
        raw = run(["bless", "--getBoot"])
        return {"source": "bless --getBoot", "entries": raw.splitlines()}
    return {"source": "unavailable", "entries": []}


def inventory():
    sysname=platform.system().lower(); machine=platform.machine().lower()
    fw="unknown"
    if Path("/sys/firmware/efi").exists(): fw="uefi"
    elif sysname=="windows": fw="uefi_or_bios"
    else: fw="bios_or_unknown"
    mem=None
    if Path("/proc/meminfo").exists():
        for line in Path("/proc/meminfo").read_text(errors="ignore").splitlines():
            if line.startswith("MemTotal:"): mem=int(line.split()[1])*1024; break
    disks=[]
    if sysname=="linux":
        ls=run(["lsblk","-J","-o","NAME,KNAME,PATH,SIZE,TYPE,FSTYPE,FSVER,LABEL,UUID,PARTUUID,PARTLABEL,PARTTYPE,MOUNTPOINTS,MODEL,SERIAL,ROTA,TRAN,PKNAME,PTTYPE,PTUUID"]) or "{}"
        try: disks=json.loads(ls).get("blockdevices",[])
        except Exception: disks=[]
    elif sysname=="windows":
        ps=shutil.which("powershell") or shutil.which("pwsh")
        if ps:
            command = r"""
$ErrorActionPreference='SilentlyContinue'
$items = @(Get-Disk | ForEach-Object {
  $d = $_
  $parts = @(Get-Partition -DiskNumber $d.Number | ForEach-Object {
    $p = $_
    $v = Get-Volume -Partition $p
    [pscustomobject]@{
      Number=$p.PartitionNumber; Guid=$p.Guid; GptType=$p.GptType
      MbrType=$p.MbrType; Size=$p.Size; Offset=$p.Offset
      DriveLetter=$p.DriveLetter; AccessPaths=@($p.AccessPaths)
      FileSystem=if($v){$v.FileSystem}else{$null}
      FileSystemLabel=if($v){$v.FileSystemLabel}else{$null}
      VolumeUniqueId=if($v){$v.UniqueId}else{$null}
    }
  })
  [pscustomobject]@{
    Number=$d.Number; FriendlyName=$d.FriendlyName; SerialNumber=$d.SerialNumber
    UniqueId=$d.UniqueId; BusType=[string]$d.BusType; MediaType=[string]$d.MediaType
    PartitionStyle=[string]$d.PartitionStyle; Size=$d.Size; IsBoot=$d.IsBoot
    IsSystem=$d.IsSystem; IsReadOnly=$d.IsReadOnly; OperationalStatus=@($d.OperationalStatus)
    Partitions=$parts
  }
})
ConvertTo-Json -InputObject $items -Depth 7 -Compress
"""
            raw=run([ps,"-NoProfile","-Command",command])
            try:
                parsed=json.loads(raw) if raw else []
                disks=parsed if isinstance(parsed,list) else ([parsed] if parsed else [])
            except Exception: disks=[]
    elif sysname=="darwin":
        disks=inventory_macos_disks()
    boot_managers=discover_boot_managers(sysname)
    networks=[]
    if sysname=="linux":
        for iface in sorted(Path("/sys/class/net").glob("*")):
            if iface.name=="lo": continue
            def read_attr(name, default="unknown"):
                try: return (iface/name).read_text().strip()
                except Exception: return default
            try: driver=(iface/"device/driver").resolve().name
            except Exception: driver="unbound"
            try: modalias=(iface/"device/modalias").read_text().strip()
            except Exception: modalias=""
            networks.append({"name":iface.name,"mac":read_attr("address"),"operstate":read_attr("operstate"),"mtu":read_attr("mtu"),"driver":driver,"driver_bound":driver!="unbound","modalias":modalias,"wireless":(iface/"wireless").exists()})
    elif sysname=="windows":
        ps=shutil.which("powershell") or shutil.which("pwsh")
        if ps:
            raw=run([ps,"-NoProfile","-Command","Get-NetAdapter | Select Name,InterfaceDescription,Status,MacAddress,DriverName,LinkSpeed | ConvertTo-Json -Compress"])
            try:
                parsed=json.loads(raw) if raw else []
                networks=parsed if isinstance(parsed,list) else ([parsed] if parsed else [])
            except Exception: networks=[]
    elif sysname=="darwin":
        raw=run(["networksetup","-listallhardwareports"]) if shutil.which("networksetup") else ""
        current={}
        for line in raw.splitlines():
            if line.startswith("Hardware Port:"):
                if current: networks.append(current)
                current={"name":line.split(":",1)[1].strip()}
            elif line.startswith("Device:") and current: current["device"]=line.split(":",1)[1].strip()
            elif line.startswith("Ethernet Address:") and current: current["mac"]=line.split(":",1)[1].strip()
        if current: networks.append(current)
    storage_candidates = build_storage_candidates(disks, sysname)
    return {
        "schema":"CHIMERA-INSTALL-INVENTORY-1",
        "timestamp":datetime.now(timezone.utc).isoformat(),
        "host_id":str(uuid.uuid4()), "os":sysname, "kernel":platform.release(),
        "architecture":machine, "firmware":fw, "cpu":platform.processor(),
        "cpu_count":os.cpu_count(), "memory_bytes":mem, "disks":disks,
        "network_devices":networks, "storage_candidates":storage_candidates, "boot_managers":boot_managers,
        "virtualization":run(["systemd-detect-virt"]) if shutil.which("systemd-detect-virt") else "unknown",
        "network_tools":{x:bool(shutil.which(x)) for x in ["ip","nmcli","iw","rfkill","networkctl"]},
        "secure_boot":run(["mokutil","--sb-state"]) if shutil.which("mokutil") else "unknown",
        "existing_os_evidence":{
            "windows":bool(Path("/Windows").exists() or Path("/mnt/c/Windows").exists()),
            "linux":bool(Path("/etc/os-release").exists()),
            "macos":sysname=="darwin"
        }
    }

def recommend(inv):
    a=inv["architecture"]
    if a in ("aarch64","arm64"):
        arch="arm64"
    elif "riscv" in a:
        arch="riscv64"
    else:
        arch="x86_64"
    ram=inv.get("memory_bytes") or 0
    if ram and ram < 2*1024**3: edition="iot"
    elif ram and ram < 4*1024**3: edition="edge"
    else: edition="desktop"
    if inv["virtualization"] not in ("unknown","none",""): edition="cvel"
    compatible=[k for k,v in EDITIONS.items() if arch in v["arch"]]
    if edition not in compatible: edition=compatible[0] if compatible else "server"
    return {"recommended_edition":edition,"target_arch":arch,"compatible_editions":compatible,
            "reason":"Hardware/firmware inventory heuristic; user selection remains authoritative."}

def network_setup_plan(inv, enable_ipv6=False):
    """Return a safe NIC-first setup proposal; never changes host networking."""
    devices = inv.get("network_devices", [])
    return {
        "step": "network-configuration",
        "required_before_storage": True,
        "detected_adapters": devices,
        "selected_adapter": None,
        "adapter_selection_required": bool(devices),
        "ipv4": {"enabled": True, "method": "dhcp", "fallback": "manual"},
        "ipv6": {"enabled": bool(enable_ipv6), "method": "slaac-or-dhcpv6" if enable_ipv6 else "disabled"},
        "dns": {"method": "dhcp", "manual_override": True},
        "proxy": {"enabled": False, "manual_configuration_available": True},
        "apply_policy": "proposal-only; platform backend and user confirmation required"
    }


def plan(inv, choice, qfs_block_size=4096, enable_ipv6=False):
    rec=recommend(inv)
    edition=choice or rec["recommended_edition"]
    if edition not in EDITIONS: raise SystemExit(f"Unknown edition: {edition}")
    if rec["target_arch"] not in EDITIONS[edition]["arch"]: raise SystemExit("Selected edition is not compatible with detected architecture")
    return {"schema":"CHIMERA-INSTALL-PLAN-1","inventory":inv,"selection":{
        "edition":edition,"architecture":rec["target_arch"],"mode":"preserve-existing-os",
        "workflow":["network-detection","network-configuration","disk-inventory","existing-boot-and-os-detection","target-selection","partition-plan","filesystem-plan","final-review-and-confirmation","install","boot-verification"],
        "network_configuration_precedes_storage":True,
        "network":network_setup_plan(inv, enable_ipv6),
        "storage_recommendation":"Ranked NVMe/SSD/HDD candidates; existing boot/system disks are protected and never recommended for automatic overwrite. Health is reported only when the platform exposes it; user selection remains authoritative.",
        "storage_candidates":inv.get("storage_candidates",[]),
        "boot":"UEFI-first; legacy fallback only when explicitly supported",
        "disk_policy":"never auto-partition or erase in unattended mode",
        "secure_boot_policy":"detect and report; signing/enrollment is an explicit step",
        "filesystem":{"native":"qfs","block_size_bytes":qfs_block_size,"sector_size_bytes":512}},
        "recommendation":rec,"identity_security":{"root_uid":0,"local_databases":["/etc/passwd","/etc/shadow","/etc/group","/etc/gshadow"],"root_password":"interactive-at-install","remote_root_login":False,"ad_providers":["sssd","winbind"],"domain_join":"explicit-administrator-action"}}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--edition",choices=EDITIONS); ap.add_argument("--qfs-block-size",type=int,default=4096); ap.add_argument("--output",default="chimera-install-plan.json"); ap.add_argument("--apply",action="store_true"); ap.add_argument("--confirm-destructive",action="store_true"); ap.add_argument("--ipv6",action="store_true",help="Enable IPv6 in the NIC setup proposal; IPv4 DHCP remains enabled")
    args=ap.parse_args(); inv=inventory(); p=plan(inv,args.edition,args.qfs_block_size,args.ipv6)
    if args.apply and not args.confirm_destructive:
        raise SystemExit("--apply requires --confirm-destructive; this installer never silently erases disks")
    if args.apply:
        p["selection"]["mode"]="apply-requested"; p["selection"]["note"]="Disk/boot mutation must be implemented by a platform-specific, signed installer backend."
    Path(args.output).write_text(json.dumps(p,indent=2),encoding="utf-8")
    print(json.dumps(p,indent=2)); return 0
if __name__=="__main__": raise SystemExit(main())
