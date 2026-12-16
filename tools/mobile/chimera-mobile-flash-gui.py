#!/usr/bin/env python3
"""Chimera II OS Mobile Edition Flash Tool GUI."""
import json,queue,subprocess,threading,sys,os,shutil
from pathlib import Path
import tkinter as tk
from tkinter import messagebox,ttk,filedialog
if getattr(sys, "frozen", False):
 ROOT=Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
 APP_DIR=ROOT/"tools"/"mobile"
else:
 APP_DIR=Path(__file__).resolve().parent
 ROOT=APP_DIR.parents[1]
BUILDER=APP_DIR/"chimera-mobile-build.py"; CLI=APP_DIR/"chimera-mobile-flash.sh"; SCANNER=APP_DIR/"chimera-device-port-scan.py"; UPGRADE=APP_DIR/"chimera-mobile-upgrade.py"
PYTHON=(shutil.which("python3") or shutil.which("python")) if getattr(sys, "frozen", False) else sys.executable
if not PYTHON: raise RuntimeError("Standalone Flash Tool requires a system Python 3 interpreter for its bundled maintenance helpers.")
class App(tk.Tk):
 def __init__(self):
  super().__init__(); self.title("Chimera II OS — Mobile Edition Flash Tool"); self.geometry("1400x900"); self.q=queue.Queue(); self._ui(); self.after(100,self._drain); self.after(250,self._poll_progress); self.detect()
 def _ui(self):
  r=ttk.Frame(self,padding=18); r.pack(fill="both",expand=True)
  ttk.Label(r,text="Chimera II OS Mobile Edition",font=("TkDefaultFont",22,"bold")).pack(anchor="w")
  ttk.Label(r,text="Universal USB/port detection • Android ADB/Fastboot • Apple usbmux • MTP • serial • Thunderbolt/USB4").pack(anchor="w",pady=(3,8))
  self.progressbar=ttk.Progressbar(r,orient="horizontal",mode="determinate",maximum=100); self.progressbar.pack(fill="x"); self.progress_text=tk.StringVar(value="0% — Ready"); ttk.Label(r,textvariable=self.progress_text).pack(anchor="w",pady=4)
  b=ttk.Frame(r); b.pack(fill="x")
  buttons=[("Scan All Ports",self.port_scan),("Detect / Inspect",self.detect),("Wake / Power-On",self.wake),("Find ROMs + Security",self.discover_roms),("Compile ROM + ISO",self.build),("Validate",self.validate),("Flash ROM",self.flash),("Advanced Generic Flash",self.generic_flash)]
  for label,fn in buttons: ttk.Button(b,text=label,command=fn).pack(side="left",padx=3)
  u=ttk.LabelFrame(r,text="Data-preserving upgrade — owner-authorized devices only (no unlock / Verified Boot / FRP bypass)",padding=8); u.pack(fill="x",pady=(8,0))
  upgrade_buttons=[("Device facts",lambda:self.upgrade("facts")),("Review upgrade plan",lambda:self.upgrade("plan")),("Backup apps + shared storage",lambda:self.upgrade("backup")),("Restore backup",lambda:self.upgrade("restore")),("Apply upgrade (userdata untouched)",lambda:self.upgrade("apply"))]
  for label,fn in upgrade_buttons: ttk.Button(u,text=label,command=fn).pack(side="left",padx=3)
  ttk.Label(u,text="Plan schema CHM-UPGRADE-MANIFEST-1 • exact serial + SHA-256 per image • userdata/metadata never written").pack(anchor="w",pady=(6,0))
  p=ttk.Panedwindow(r,orient="horizontal"); p.pack(fill="both",expand=True,pady=12); a=ttk.LabelFrame(p,text="Devices / hardware / software",padding=10); z=ttk.LabelFrame(p,text="Build / flash log",padding=10); p.add(a,weight=1); p.add(z,weight=2)
  self.info=self._scrolled_text(a); self.log=self._scrolled_text(z); self.status=tk.StringVar(value="Ready"); ttk.Label(r,textvariable=self.status).pack(anchor="w")
 def _scrolled_text(self,parent):
  """Create a text pane with independent vertical and horizontal scrolling."""
  frame=ttk.Frame(parent); frame.pack(fill="both",expand=True)
  widget=tk.Text(frame,state="disabled",wrap="none",undo=False)
  vertical=ttk.Scrollbar(frame,orient="vertical",command=widget.yview)
  horizontal=ttk.Scrollbar(frame,orient="horizontal",command=widget.xview)
  widget.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
  widget.grid(row=0,column=0,sticky="nsew")
  vertical.grid(row=0,column=1,sticky="ns")
  horizontal.grid(row=1,column=0,sticky="ew")
  frame.grid_rowconfigure(0,weight=1); frame.grid_columnconfigure(0,weight=1)
  return widget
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
   except Exception as e:
    self.q.put(("log","ERROR: "+str(e)))
    self.q.put(("status","Failed — see log"))
   else:
    self.q.put(("status","Ready"))
  threading.Thread(target=w,daemon=True).start()
 def cmd(self,args,title=""):
  p=subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=900)
  self.q.put(("info",(title+"\n" if title else "")+p.stdout)); self.q.put(("log",p.stdout))
  if p.returncode != 0: raise RuntimeError(f"{title or args[0]} exited with code {p.returncode}")
 def port_scan(self): self.work(lambda:self.cmd([PYTHON,str(SCANNER),"--json"],"UNIVERSAL HOST-PORT INVENTORY"))
 def detect(self): self.work(lambda:self.cmd([PYTHON,str(BUILDER),"--detect"],"DEVICE + SOFTWARE DETECTION"))
 def wake(self): self.work(lambda:self.cmd([PYTHON,str(BUILDER),"--detect","--power-on"]))
 def discover_roms(self): self.work(lambda:self.cmd([PYTHON,str(BUILDER),"--discover-roms"],"ROM / PUBLIC SECURITY METADATA"))
 def build(self): self.work(lambda:self.cmd([PYTHON,str(BUILDER),"--build"]))
 def validate(self):
  p=ROOT/"build/mobile/last-build.json"
  if not p.exists(): messagebox.showerror("Validation","Build first."); return
  r=json.loads(p.read_text()); self.put(self.info,json.dumps({"ROM":r["rom"],"ROM_SHA256":r["rom_sha256"],"ISO":r["iso"],"ISO_SHA256":r["iso_sha256"],"profile":r["profile"]["id"],"target":r["target"]},indent=2,ensure_ascii=False))
 def flash(self):
  if not (ROOT/"build/mobile/last-build.json").exists(): messagebox.showerror("Flash","Build the exact-device ROM first."); return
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
 def generic_flash(self):
  if not messagebox.askyesno("DANGEROUS GENERIC FLASH","This bypasses the exact-device Chimera profile and can permanently brick the phone.\n\nYou must provide an exact Fastboot serial and a signed/verified manifest with partition names, image paths and SHA-256 values.\n\nContinue?"): return
  win=tk.Toplevel(self); win.title("Advanced Generic Fastboot Flash"); win.grab_set(); f=ttk.Frame(win,padding=16); f.pack(fill="both",expand=True)
  ttk.Label(f,text="Exact Fastboot serial").grid(row=0,column=0,sticky="w"); serial=tk.StringVar(); ttk.Entry(f,textvariable=serial,width=55).grid(row=0,column=1,pady=4)
  ttk.Label(f,text="Generic manifest JSON").grid(row=1,column=0,sticky="w"); manifest=tk.StringVar(); ttk.Entry(f,textvariable=manifest,width=55).grid(row=1,column=1,pady=4)
  ack=tk.BooleanVar(); ttk.Checkbutton(f,text="I understand this may brick the device.",variable=ack).grid(row=2,column=0,columnspan=2,sticky="w",pady=8)
  def go():
   if not serial.get().strip() or not manifest.get().strip() or not ack.get(): messagebox.showerror("Required","Serial, manifest and acknowledgement are required.",parent=win); return
   if not Path(manifest.get()).is_file(): messagebox.showerror("Manifest","Manifest file does not exist.",parent=win); return
   if not messagebox.askyesno("FINAL CONFIRMATION","Type the required acknowledgement in the next prompt to proceed.",parent=win): return
   win.destroy()
   def run():
    env=os.environ.copy(); env["GENERIC_SERIAL"]=serial.get().strip(); env["GENERIC_MANIFEST"]=manifest.get().strip(); env["CHIMERA_GENERIC_FLASH_ACK"]="I_UNDERSTAND_GENERIC_FLASH_IS_DANGEROUS"
    p=subprocess.run(["bash",str(CLI),"generic-flash"],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,input="GENERIC FLASH CHIMERA\n",timeout=900); self.q.put(("log",p.stdout)); self.q.put(("info",p.stdout))
    if p.returncode != 0: raise RuntimeError(f"generic flash adapter exited with code {p.returncode}")
   self.work(run)
  ttk.Button(f,text="Proceed to final typed confirmation",command=go).grid(row=3,column=0,columnspan=2,pady=10)
if __name__=="__main__": App().mainloop()
