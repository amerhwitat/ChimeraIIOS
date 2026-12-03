#!/usr/bin/env python3
"""Detect host compiler/runtime commands; does not install or claim target support."""
import json,shutil,subprocess
TOOLS={"C":["cc","gcc","clang"],"C++":["c++","g++","clang++"],"Java":["javac"],"Perl":["perl"],"Python":["python3","python"],".NET":["dotnet"]}
out={}
for label,candidates in TOOLS.items():
    command=next((x for x in candidates if shutil.which(x)),None)
    detail=None
    if command:
        try:
            p=subprocess.run([shutil.which(command),"--version"],capture_output=True,text=True,timeout=5)
            lines=(p.stdout or p.stderr).strip().splitlines()
            detail={"path":shutil.which(command),"version":lines[0] if lines else "unknown"}
        except (OSError,subprocess.TimeoutExpired):detail={"path":shutil.which(command),"version":"probe failed"}
    out[label]={"available":command is not None,"command":command,"details":detail,"koronos_target_verified":False}
print(json.dumps({"schema":"KORONOS-TOOLCHAIN-INVENTORY-1","toolchains":out},indent=2))
