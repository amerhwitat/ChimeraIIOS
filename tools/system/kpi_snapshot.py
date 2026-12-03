#!/usr/bin/env python3
"""Read-only portable KPI snapshot; unavailable values are null, never fabricated."""
import json, os, platform, time
from pathlib import Path

def read(path):
    try: return Path(path).read_text().strip()
    except OSError: return None

def cpu():
    raw=read("/proc/stat")
    if not raw: return None
    p=raw.splitlines()[0].split()
    if not p or p[0]!="cpu": return None
    v=list(map(int,p[1:])); return {"total":sum(v),"idle":v[3]+(v[4] if len(v)>4 else 0)}

def memory():
    raw=read("/proc/meminfo")
    if not raw: return None
    d={}
    for line in raw.splitlines():
        p=line.split()
        if len(p)>1 and p[0].endswith(":"):
            try:d[p[0][:-1]]=int(p[1])*1024
            except ValueError:pass
    t,a=d.get("MemTotal"),d.get("MemAvailable")
    return {"total_bytes":t,"available_bytes":a,"used_percent":round((t-a)*100/t,2) if t and a is not None else None}

def network():
    root=Path("/sys/class/net")
    if not root.exists():return None
    out=[]
    for p in sorted(root.iterdir()):
        if p.name=="lo":continue
        row={"interface":p.name,"state":read(p/"operstate")}
        for n in ("rx_bytes","tx_bytes","rx_errors","tx_errors","rx_dropped","tx_dropped"):
            try:row[n]=int((p/"statistics"/n).read_text())
            except (OSError,ValueError):row[n]=None
        out.append(row)
    return out

def snapshot():
    linux=platform.system()=="Linux"
    proc=Path("/proc")
    return {"schema":"KORONOS-KPI-SNAPSHOT-1","timestamp_unix":time.time(),
      "platform":platform.system(),"architecture":platform.machine(),"cpu_count":os.cpu_count(),
      "metrics":{"cpu_counters":cpu() if linux else None,"memory":memory() if linux else None,
       "network":network() if linux else None,
       "process_count":sum(1 for p in proc.iterdir() if p.name.isdigit()) if linux and proc.exists() else None,
       "load_average":list(os.getloadavg()) if linux and hasattr(os,"getloadavg") else None}}
if __name__=="__main__":print(json.dumps(snapshot(),indent=2,sort_keys=True))
