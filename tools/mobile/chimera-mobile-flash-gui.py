#!/usr/bin/env python3
"""Chimera II OS Mobile Edition Flash Tool GUI."""
import json,queue,subprocess,threading,sys
from pathlib import Path
import tkinter as tk
from tkinter import messagebox,ttk,filedialog
ROOT=Path(__file__).resolve().parents[2]; BUILDER=Path(__file__).with_name("chimera-mobile-build.py"); CLI=Path(__file__).with_name("chimera-mobile-flash.sh"); SCANNER=Path(__file__).with_name("chimera-device-port-scan.py"); UPGRADE=Path(__file__).with_name("chimera-mobile-upgrade.py"); PYTHON=sys.executable
class App(tk.Tk):
 def __init__(self):
  super().__init__(); self.title("Chimera II OS — Mobile Edition Flash Tool"); self.geometry("1400x900"); self.q=queue.Queue(); self._ui(); self.after(100,self._drain); self.after(250,self._poll_progress); self.detect()
 def _ui(self):
  r=ttk.Frame(self,padding=18); r.pack(fill="both",expand=True)
  ttk.Label(r,text="Chimera II OS Mobile Edition",font=("TkDefaultFont",22,"bold")).pack(anchor="w")
  ttk.Label(r,text="Universal USB/port detection • Android ADB/Fastboot • Apple usbmux • MTP • serial • Thunderbolt/USB4").pack(anchor="w",pady=(3,8))
  self.progressbar=ttk.Progressbar(r,orient="horizontal",mode="determinate",maximum=100); self.progressbar.pack(fill="x"); self.progress_text=tk.StringVar(value="0% — Ready"); ttk.Label(r,textvariable=self.progress_text).pack(anchor="w",pady=4)
  b=ttk.Frame(r); b.pack(fill="x")
  buttons=[("Scan All Ports",self.port_scan),("Detect / Inspect",self.detect),("Wake / Power-On",self.wake),("Find ROMs + Security",self.discover_roms),("Build device package + ISO",self.build),("Validate",self.validate),("Flash ROM",self.flash)]
  for label,fn in buttons:
   button=ttk.Button(b,text=label,command=fn)
   if label=="Flash ROM":
    self.flash_button=button
    button.state(["disabled"])
   button.pack(side="left",padx=3)
  u=ttk.LabelFrame(r,text="Data-preserving upgrade — owner-authorized devices only (no unlock / Verified Boot / FRP bypass)",padding=8); u.pack(fill="x",pady=(8,0))
  upgrade_buttons=[("Device facts",lambda:self.upgrade("facts")),("Review upgrade plan",lambda:self.upgrade("plan")),("Backup apps + shared storage",lambda:self.upgrade("backup")),("Restore backup",lambda:self.upgrade("restore")),("Apply upgrade (userdata untouched)",lambda:self.upgrade("apply"))]
  for label,fn in upgrade_buttons: ttk.Button(u,text=label,command=fn).pack(side="left",padx=3)
  ttk.Label(u,text="Plan schema CHM-UPGRADE-MANIFEST-1 • exact serial + SHA-256 per image • userdata/metadata never written").pack(anchor="w",pady=(6,0))
  ttk.Label(r,text="Device-aware research package only until an exact vendor-authorized profile and signed partition images are available. No OEM/Verified Boot/FRP bypass.").pack(anchor="w",pady=(4,0))
  p=ttk.Panedwindow(r,orient="horizontal"); p.pack(fill="both",expand=True,pady=12); a=ttk.LabelFrame(p,text="Devices / hardware / software",padding=10); z=ttk.LabelFrame(p,text="Build / flash log",padding=10); p.add(a,weight=1); p.add(z,weight=2)
  self.info=tk.Text(a,state="disabled",wrap="word"); self.info.pack(fill="both",expand=True); self.log=tk.Text(z,state="disabled",wrap="word"); self.log.pack(fill="both",expand=True); self.status=tk.StringVar(value="Ready"); ttk.Label(r,textvariable=self.status).pack(anchor="w")
 def put(self,w,s): w.configure(state="normal"); w.insert("end",str(s)+"\n"); w.see("end"); w.configure(state="disabled")
 def _drain(self):
  try:
   while True:
    k,s=self.q.get_nowait()
    if k=="status": self.status.set(s)
    else: self.put(self.info if k=="info" else self.log,s)
  except queue.Empty: pass
  self.after(100,self._drain)
 def _poll_progress(self):
  p=ROOT/"build/mobile/aurora-progress/state.json"
  if p.is_file():
   try: d=json.loads(p.read_text()); self.progressbar["value"]=max(0,min(100,int(d.get("percent",0)))); self.progress_text.set(f'{self.progressbar["value"]}% — {d.get("message_en","")} / {d.get("message_ar","")}')
   except Exception: pass
  self.after(250,self._poll_progress)
 def work(self,fn):
  self.q.put(("status","Working…"))
  def w():
   try: fn()
   except Exception as e: self.q.put(("log","ERROR: "+str(e)))
   finally: self.q.put(("status","Ready"))
  threading.Thread(target=w,daemon=True).start()
 def cmd(self,args,title=""):
  p=subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT); self.q.put(("info",(title+"\n" if title else "")+p.stdout)); self.q.put(("log",p.stdout))
 def port_scan(self): self.work(lambda:self.cmd([PYTHON,str(SCANNER),"--json"],"UNIVERSAL HOST-PORT INVENTORY"))
 def detect(self): self.work(lambda:self.cmd([PYTHON,str(BUILDER),"--detect"],"DEVICE + SOFTWARE DETECTION"))
 def wake(self): self.work(lambda:self.cmd([PYTHON,str(BUILDER),"--detect","--power-on"]))
 def discover_roms(self): self.work(lambda:self.cmd([PYTHON,str(BUILDER),"--discover-roms"],"ROM / PUBLIC SECURITY METADATA"))
 def build(self): self.work(lambda:self.cmd([PYTHON,str(BUILDER),"--build"]))
 def validate(self):
  p=ROOT/"build/mobile/last-build.json"
  if not p.exists(): messagebox.showerror("Validation","Build first."); return
  r=json.loads(p.read_text())
  self.flash_button.state(["disabled"])  # Direct flash remains disabled; use the owner-authorized Upgrade Apply flow.
  self.put(self.info,json.dumps({"ROM":r["rom"],"ROM_SHA256":r["rom_sha256"],"ISO":r["iso"],"ISO_SHA256":r["iso_sha256"],"profile":r["profile"]["id"],"target":r["target"],"flashable":r.get("flashable",False),"payload_kind":r.get("payload_kind","unknown"),"flashability_reason":r.get("flashability_reason","")},indent=2,ensure_ascii=False))
 def flash(self):
  if not (ROOT/"build/mobile/last-build.json").exists(): messagebox.showerror("Flash","Build the exact-device package first."); return
  report=json.loads((ROOT/"build/mobile/last-build.json").read_text())
  if report.get("flashable") is not True:
   messagebox.showerror("Flash","No verified vendor-authorized partition image set exists for this device profile. This package is not flashable; no phone partitions will be written.")
   return
  if not messagebox.askyesno("Confirm flash","Exact profile, live serial, partitions and SHA-256 will be rechecked before writing. Continue?"): return
  self.work(lambda:self.cmd(["bash",str(CLI),"flash"]))
 def upgrade(self,mode):
  if not UPGRADE.is_file(): messagebox.showerror("Upgrade","Upgrade planner is missing: "+str(UPGRADE)); return
  if mode=="facts":
   self.work(lambda:self.cmd([PYTHON,str(UPGRADE),"--facts"],"OWNER-AUTHORIZED DEVICE FACTS")); return
  if mode=="backup":
   folder=filedialog.askdirectory(title="Backup destination for apps and shared storage")
   if not folder: return
   self.work(lambda:self.cmd([PYTHON,str(UPGRADE),"--backup",folder],"DEVICE BACKUP")); return
  if mode=="restore":
   archive=filedialog.askopenfilename(title="ADB backup archive",filetypes=[("ADB backup","*.ab"),("All files","*.*")])
   if not archive: return
   if not messagebox.askyesno("Restore backup","Restore the selected archive to the one connected authorized device? The device will show its own confirmation prompt."): return
   self.work(lambda:self.cmd([PYTHON,str(UPGRADE),"--restore",archive],"DEVICE RESTORE")); return
  manifest=filedialog.askopenfilename(title="Upgrade plan",filetypes=[("Upgrade plan","*.json"),("All files","*.*")])
  if not manifest: return
  if mode=="plan":
   self.work(lambda:self.cmd([PYTHON,str(UPGRADE),"--plan",manifest],"DATA-PRESERVING UPGRADE PLAN REVIEW")); return
  if not messagebox.askyesno("Confirm data-preserving upgrade","The planner will recheck the exact live serial, locked-bootloader state, every image SHA-256 and that userdata/metadata are never written.\n\nIt will not unlock a bootloader, disable Verified Boot or bypass FRP.\n\nContinue?"): return
  backup=messagebox.askyesno("Backup before writing","Take an ADB backup of apps and shared storage before writing partitions?\n\nChoose No only if you already have a verified backup.")
  skip=[] if backup else ["--skip-backup"]
  if not backup and not messagebox.askyesno("Skip backup","No backup will be taken. The upgrade still leaves userdata/metadata untouched, but a rollback copy will be missing. Continue?"): return
  def run():
   args=[PYTHON,str(UPGRADE),"--apply",manifest,"--accept-owner-authorization"]+skip
   self.cmd(args,"OWNER-AUTHORIZED DATA-PRESERVING UPGRADE")
  self.work(run)

if __name__=="__main__": App().mainloop()
