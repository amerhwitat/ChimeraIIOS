#!/usr/bin/env python3
"""Shared command dispatcher with native, Linux-userland, BusyBox and Toybox providers."""
from __future__ import annotations
import argparse, datetime, json, os, platform, shutil, socket, subprocess, sys
from pathlib import Path

VERSION = "2.0.0"
ALIASES = {"dir":"ls","ll":"ls","type":"cat","Get-Content":"cat","copy":"cp","Copy-Item":"cp","move":"mv","Move-Item":"mv","del":"rm","erase":"rm","Remove-Item":"rm","cls":"clear"}
PROVIDERS = {
 "linux":{"bash":["bash"],"sh":["sh"],"zsh":["zsh"],"fish":["fish"],"powershell":["pwsh","powershell"],"cmd":[]},
 "macos":{"bash":["bash"],"sh":["sh"],"zsh":["zsh"],"fish":["fish"],"powershell":["pwsh"],"cmd":[]},
 "windows":{"bash":["bash"],"sh":["sh"],"zsh":[],"fish":["fish"],"powershell":["pwsh","powershell"],"cmd":["cmd.exe"]}}
# Names here identify Linux userland commands, not a claim that each is installed.
LINUX_COMMANDS = set("""[
  ac awk basename bash bc bzip2 cal cat chgrp chmod chown chroot cksum clear cmp comm cp cpio
  crontab curl cut date dd df diff dirname dmesg du echo egrep env expand expr factor fallocate
  false fdisk file find flock fmt fold free fsck fuser getopt getconf getent grep groups gunzip
  gzip head host hostname id ifconfig install ip ipcrm ipcs jobs join kill killall less ln logger
  logname ls lsattr lsblk lscpu lsmod lsof lspci lsusb make md5sum mkdir mkfifo mknod mktemp
  modinfo modprobe more mount mountpoint mv nc netstat nice nl nohup nproc nsenter od paste
  patch pgrep pidof ping pkill pmap pr printenv printf ps ptx pwd readlink realpath renice reset
  rev rm rmdir route rsync runuser sed seq sha1sum sha256sum sha512sum shred shuf sleep sort split
  ss stat strings stty su sudo sum sync tac tail tar tee test time timeout touch tr traceroute
  tree true tty uname unexpand uniq unlink unshare uptime users uudecode uuencode uuidgen vdir
  vi vim vmstat w wall watch wc wget whereis which who whoami xargs xxd yes zcat
]""".replace("[","").replace("]","").split())

def load_catalog_commands():
 """Load canonical Linux/Bash command names from catalogs vendored in this repository."""
 root = Path(__file__).resolve().parents[2]
 candidates = [root/"system"/"commands"/"chimera-command-list.json",
               root/"catalogs"/"chimera-command-list.json",
               root/"catalogs"/"command-catalog.json"]
 catalog_dir = root/"catalogs"
 if catalog_dir.is_dir():
  candidates.extend(catalog_dir.rglob("*command*.json"))
 names = set()
 for path in dict.fromkeys(candidates):
  try:
   data=json.loads(path.read_text(encoding="utf-8"))
   values=data.get("linux_bash", [])
   if isinstance(values,list):
    for item in values:
     value=item if isinstance(item,str) else (item.get("name") or item.get("command") or item.get("id")) if isinstance(item,dict) else None
     if isinstance(value,str) and value and not any(ch.isspace() for ch in value):
      names.add(value)
  except (OSError,ValueError,TypeError):
   continue
 return names

LINUX_COMMANDS.update(load_catalog_commands())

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
   else: print("usage: uname [-asnmr]",file=sys.stderr); return 2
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
   if len(args)!=2: print("cp: usage: cp SOURCE DEST (full GNU options require a Linux provider)",file=sys.stderr); return 2
   src,dst=map(Path,args)
   if src.is_dir(): print("cp: directory copy requires a Linux provider",file=sys.stderr); return 2
   shutil.copy2(src,dst); return 0
  if name=="mv":
   if len(args)!=2: print("mv: usage: mv SOURCE DEST (full GNU options require a Linux provider)",file=sys.stderr); return 2
   shutil.move(args[0],args[1]); return 0
  if name=="rm":
   if len(args)!=1: print("rm: usage: rm FILE (recursive/options require a Linux provider)",file=sys.stderr); return 2
   Path(args[0]).unlink(); return 0
  if name=="clear":
   if os.environ.get("TERM"): print("\033[2J\033[H",end="")
   return 0
 except (OSError,ValueError) as exc:
  print(f"{name}: {exc}",file=sys.stderr); return 1
 return None

def linux_provider(profile=None):
 selected=profile or host_profile()
 if selected=="linux":
  return ("native-linux",None)
 if selected=="windows":
  wsl=provider_path(["wsl.exe","wsl"])
  if wsl:return ("wsl",wsl)
 if selected in ("windows","macos") and os.environ.get("KORONOS_LINUX_CONTAINER_IMAGE","").strip():
  container=provider_path(["podman","docker"])
  if container:return ("container",container)
 return (None,None)

def resolve_executable(command, provider="auto", profile=None):
 selected=profile or host_profile()
 if provider not in ("auto","native","linux","busybox","toybox"):
  return None,None
 if provider in ("auto","native"):
  found=shutil.which(command)
  if found:return (found,[])
  if provider=="native": return None,None
 if provider in ("auto","busybox"):
  found=shutil.which("busybox")
  if found:return (found,[command])
 if provider in ("auto","toybox"):
  found=shutil.which("toybox")
  if found:return (found,[command])
 if provider in ("auto","linux"):
  kind,path=linux_provider(selected)
  if kind=="native-linux":
   # Linux PATH has already been searched. BusyBox/Toybox applets are checked above.
   return None,None
  if kind=="wsl":
   # Fixed Bash program; user command and arguments remain distinct argv values.
   return (path,["--exec","bash","-c",'command "$@"',"_",command])
  if kind=="container":
   image=os.environ.get("KORONOS_LINUX_CONTAINER_IMAGE","").strip()
   return (path,["run","--rm","-i","-v",f"{Path.cwd()}:/work","-w","/work",image,command])
 return None,None

def run_command(command,args,profile=None,provider="auto"):
 canonical=ALIASES.get(command,command)
 selected=profile or host_profile()
 if selected not in PROVIDERS:
  print(f"koronos: unsupported host profile: {selected}",file=sys.stderr); return 2
 # Prefer real Linux utilities on Linux hosts; this preserves GNU options and semantics.
 if provider in ("auto","linux") and selected=="linux":
  executable=shutil.which(canonical)
  if executable:
   try:return subprocess.run([executable,*args],check=False).returncode
   except OSError as exc: print(f"koronos: cannot execute {executable}: {exc}",file=sys.stderr); return 126
 if provider in ("auto","linux") and canonical in LINUX_COMMANDS:
  executable,prefix=resolve_executable(canonical,"linux",selected)
  if executable:
   try:return subprocess.run([executable,*(prefix or []),*args],check=False).returncode
   except OSError as exc: print(f"koronos: cannot execute Linux provider {executable}: {exc}",file=sys.stderr); return 126
 if provider in ("auto","native"):
  executable=shutil.which(canonical)
  if executable:
   try:return subprocess.run([executable,*args],check=False).returncode
   except OSError as exc: print(f"koronos: cannot execute {executable}: {exc}",file=sys.stderr); return 126
 if provider in ("auto","busybox","toybox"):
  executable,prefix=resolve_executable(canonical,provider,selected)
  if executable:
   try:return subprocess.run([executable,*(prefix or []),*args],check=False).returncode
   except OSError as exc: print(f"koronos: cannot execute applet provider {executable}: {exc}",file=sys.stderr); return 126
 result=builtin(canonical,args)
 if result is not None:return result
 print(f"koronos: command '{command}' unavailable for {selected}; install a native/Linux provider or enable WSL on Windows",file=sys.stderr)
 return 127

def capabilities():
 profile=host_profile()
 linux_kind,linux_path=linux_provider(profile)
 linux_exec=bool(shutil.which("bash")) if profile=="linux" else bool(linux_path)
 return {"schema":"KORONOS-COMMAND-CAPABILITIES-2","version":VERSION,"host_profile":profile,
  "execution_model":"argv-no-shell","linux_command_catalog_count":len(LINUX_COMMANDS),
  "linux_userland_provider":{"kind":linux_kind or ("native-linux" if profile=="linux" else None),"path":linux_path or shutil.which("bash"),"available":linux_exec},
  "native_builtins":["pwd","echo","true","false","uname","whoami","hostname","date","ls","cat","mkdir","cp","mv","rm","clear"],
  "provider_shells":{k:provider_path(v) if v else None for k,v in PROVIDERS[profile].items()},
  "applets":{"busybox":provider_path(["busybox"]),"toybox":provider_path(["toybox"])},
  "not_supported":["shell-language parsing","cross-OS syscall emulation","PowerShell/CMD/Bash syntax translation","privilege escalation","Linux-only kernel interfaces on non-Linux hosts"]}

def main(argv=None):
 p=argparse.ArgumentParser(prog="koronos",description="Cross-platform command dispatcher; Linux tools require a Linux userland provider")
 sub=p.add_subparsers(dest="action",required=True)
 sub.add_parser("capabilities")
 providers=sub.add_parser("providers"); providers.add_argument("--json",action="store_true")
 run=sub.add_parser("run"); run.add_argument("--profile",choices=sorted(PROVIDERS),default=None); run.add_argument("--provider",choices=["auto","native","linux","busybox","toybox"],default="auto"); run.add_argument("command"); run.add_argument("args",nargs=argparse.REMAINDER)
 shell=sub.add_parser("shell"); shell.add_argument("name",choices=["bash","sh","zsh","fish","powershell","cmd"]); shell.add_argument("args",nargs=argparse.REMAINDER)
 ns=p.parse_args(argv)
 if ns.action=="capabilities": print(json.dumps(capabilities(),indent=2)); return 0
 if ns.action=="providers":
  data=capabilities()
  output={"shells":data["provider_shells"],"linux_userland":data["linux_userland_provider"],"applets":data["applets"]}
  if ns.json: print(json.dumps(output,indent=2))
  else:
   for group,items in output.items():
    if isinstance(items,dict):
     for name,value in items.items(): print(f"{group}.{name}\t{value or 'not installed'}")
    else: print(f"{group}\t{items}")
  return 0
 if ns.action=="run": return run_command(ns.command,ns.args,ns.profile,ns.provider)
 executable=provider_path(PROVIDERS[host_profile()].get(ns.name,[]))
 if not executable: print(f"koronos: shell provider '{ns.name}' is not installed",file=sys.stderr); return 127
 try:return subprocess.run([executable,*ns.args],check=False).returncode
 except OSError as exc: print(f"koronos: {exc}",file=sys.stderr); return 126
if __name__=="__main__": raise SystemExit(main())
