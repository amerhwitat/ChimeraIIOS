#!/usr/bin/env python3
"""Shared, shell-free command dispatcher for Koronos-family hosted environments."""
from __future__ import annotations
import argparse, datetime, json, os, platform, shutil, socket, subprocess, sys
from pathlib import Path

VERSION = "1.0.0"
ALIASES = {"dir":"ls","ll":"ls","type":"cat","Get-Content":"cat","copy":"cp","Copy-Item":"cp","move":"mv","Move-Item":"mv","del":"rm","erase":"rm","Remove-Item":"rm","cls":"clear"}
PROVIDERS = {
 "linux":{"bash":["bash"],"sh":["sh"],"zsh":["zsh"],"fish":["fish"],"powershell":["pwsh","powershell"],"cmd":[]},
 "macos":{"bash":["bash"],"sh":["sh"],"zsh":["zsh"],"fish":["fish"],"powershell":["pwsh"],"cmd":[]},
 "windows":{"bash":["bash"],"sh":["sh"],"zsh":[],"fish":["fish"],"powershell":["pwsh","powershell"],"cmd":["cmd.exe"]}}
def host_profile():
 return "windows" if sys.platform=="win32" else ("macos" if sys.platform=="darwin" else "linux")
def provider_path(names):
 for name in names:
  found=shutil.which(name)
  if found:return found
 return None
def builtin(name,args):
 try:
  if name=="pwd": print(Path.cwd()); return 0
  if name=="echo": print(" ".join(args)); return 0
  if name=="true": return 0
  if name=="false": return 1
  if name=="uname":
   if "-a" in args or "--all" in args: print(" ".join((platform.system(),platform.node(),platform.release(),platform.version(),platform.machine())))
   elif "-m" in args: print(platform.machine())
   elif "-n" in args: print(platform.node())
   elif "-r" in args: print(platform.release())
   elif "-s" in args or not args: print(platform.system())
   else: print("usage: uname [-asnmr]"); return 2
   return 0
  if name=="whoami": print(os.environ.get("USERNAME") or os.environ.get("USER") or "unknown"); return 0
  if name=="hostname": print(socket.gethostname()); return 0
  if name=="date": print(datetime.datetime.now().astimezone().isoformat(timespec="seconds")); return 0
  if name=="ls":
   path=Path(args[0]) if args else Path(".")
   entries=sorted(path.iterdir(),key=lambda p:(not p.is_dir(),p.name.casefold())) if path.is_dir() else [path]
   for entry in entries: print(entry.name+(os.sep if entry.is_dir() else ""))
   return 0
  if name=="cat":
   if not args: print("cat: expected at least one file",file=sys.stderr); return 2
   for raw in args:
    try: sys.stdout.write(Path(raw).read_text(encoding="utf-8",errors="replace"))
    except OSError as exc: print(f"cat: {raw}: {exc}",file=sys.stderr); return 1
   return 0
  if name=="mkdir":
   if not args: print("mkdir: expected a directory",file=sys.stderr); return 2
   for raw in args: Path(raw).mkdir(parents=False,exist_ok=False)
   return 0
  if name=="cp":
   if len(args)!=2: print("cp: usage: cp SOURCE DEST",file=sys.stderr); return 2
   src,dst=map(Path,args)
   if src.is_dir(): print("cp: directory copy unsupported by builtin",file=sys.stderr); return 2
   shutil.copy2(src,dst); return 0
  if name=="mv":
   if len(args)!=2: print("mv: usage: mv SOURCE DEST",file=sys.stderr); return 2
   shutil.move(args[0],args[1]); return 0
  if name=="rm":
   if len(args)!=1: print("rm: usage: rm FILE (directories require a host provider)",file=sys.stderr); return 2
   Path(args[0]).unlink(); return 0
  if name=="clear":
   if os.environ.get("TERM"): print("\033[2J\033[H",end="")
   return 0
 except (OSError,ValueError) as exc:
  print(f"{name}: {exc}",file=sys.stderr); return 1
 return None
def resolve(command,profile=None):
 return ALIASES.get(command,command),profile or host_profile()
def run_command(command,args,profile=None):
 canonical,selected=resolve(command,profile)
 if selected not in PROVIDERS: print(f"koronos: unsupported host profile: {selected}",file=sys.stderr); return 2
 result=builtin(canonical,args)
 if result is not None:return result
 executable=shutil.which(canonical)
 if executable is None: print(f"koronos: command '{command}' unavailable on {selected}; install a provider",file=sys.stderr); return 127
 try:return subprocess.run([executable,*args],check=False).returncode
 except OSError as exc: print(f"koronos: cannot execute {executable}: {exc}",file=sys.stderr); return 126
def capabilities():
 profile=host_profile()
 return {"schema":"KORONOS-COMMAND-CAPABILITIES-1","version":VERSION,"host_profile":profile,"execution_model":"argv-no-shell",
 "native_builtins":["pwd","echo","true","false","uname","whoami","hostname","date","ls","cat","mkdir","cp","mv","rm","clear"],
 "provider_shells":{k:provider_path(v) if v else None for k,v in PROVIDERS[profile].items()},
 "not_supported":["shell-language parsing","cross-OS syscall emulation","PowerShell/CMD/Bash syntax translation","privilege escalation"]}
def main(argv=None):
 p=argparse.ArgumentParser(prog="koronos",description="Shell-free cross-platform command adapter")
 sub=p.add_subparsers(dest="action",required=True)
 sub.add_parser("capabilities")
 providers=sub.add_parser("providers"); providers.add_argument("--json",action="store_true")
 run=sub.add_parser("run"); run.add_argument("--profile",choices=sorted(PROVIDERS),default=None); run.add_argument("command"); run.add_argument("args",nargs=argparse.REMAINDER)
 shell=sub.add_parser("shell"); shell.add_argument("name",choices=["bash","sh","zsh","fish","powershell","cmd"]); shell.add_argument("args",nargs=argparse.REMAINDER)
 ns=p.parse_args(argv)
 if ns.action=="capabilities": print(json.dumps(capabilities(),indent=2)); return 0
 if ns.action=="providers":
  data=capabilities()["provider_shells"]
  if ns.json: print(json.dumps(data,indent=2))
  else:
   for name,path in data.items(): print(f"{name}\t{path or 'not installed'}")
  return 0
 if ns.action=="run": return run_command(ns.command,ns.args,ns.profile)
 executable=provider_path(PROVIDERS[host_profile()].get(ns.name,[]))
 if not executable: print(f"koronos: shell provider '{ns.name}' is not installed",file=sys.stderr); return 127
 try:return subprocess.run([executable,*ns.args],check=False).returncode
 except OSError as exc: print(f"koronos: {exc}",file=sys.stderr); return 126
if __name__=="__main__": raise SystemExit(main())
