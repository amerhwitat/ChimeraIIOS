#!/usr/bin/env python3
"""Authorized Android maintenance GUI. No security-control bypasses."""
import hashlib,json,re,shutil,subprocess,threading,queue
from datetime import datetime, timezone
from pathlib import Path
import tkinter as tk
from tkinter import filedialog,messagebox,ttk

ROOT=Path(__file__).resolve().parent
TRUST=ROOT/"trust"/"approved-keys.json"
ALLOWED={"boot","vendor_boot","dtbo","recovery","system","vendor","product","super"}

def run(args,timeout=25):
    p=subprocess.run(args,capture_output=True,text=True,timeout=timeout,check=False)
    return p.returncode,(p.stdout or "")+"\n"+(p.stderr or "")
def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1048576),b""): h.update(b)
    return h.hexdigest()
def child(base,name):
    p=(base/name).resolve()
    if base.resolve() not in p.parents: raise ValueError("Package path escapes its directory")
    return p
def var(out,key):
    m=re.search(r"(?im)^\s*(?:\(bootloader\)\s*)?"+re.escape(key)+r":\s*(\S+)",out)
    return m.group(1) if m else "unknown"

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title("Koronos Mobile Maintenance")
        self.geometry("900x620"); self.minsize(760,520)
        self.device=None; self.devices=[]; self.manifest=None; self.package=None; self.verified=None
        self.ui_queue=queue.Queue()
        self.after(50,self._drain_ui_queue)
        self.ui(); self.log("Ready. Connect an Android device; install platform-tools.")
    def ui(self):
        f=ttk.Frame(self,padding=14); f.pack(fill="both",expand=True)
        ttk.Label(f,text="Mobile Maintenance",font=("Segoe UI",20,"bold")).pack(anchor="w")
        ttk.Label(f,text="Device discovery • OEM-authorized updates • signed firmware only").pack(anchor="w",pady=(0,10))
        bar=ttk.Frame(f); bar.pack(fill="x")
        ttk.Button(bar,text="Refresh devices",command=self.refresh).pack(side="left")
        ttk.Button(bar,text="Back up shared storage",command=self.backup_storage).pack(side="left",padx=6)
        ttk.Button(bar,text="Restore shared storage",command=self.restore_storage).pack(side="left",padx=6)
        ttk.Button(bar,text="Select firmware manifest",command=self.select).pack(side="left",padx=8)
        self.dlabel=ttk.Label(f,text="Device: not detected"); self.dlabel.pack(anchor="w",pady=8)
        self.device_select=ttk.Combobox(f,state="readonly"); self.device_select.pack(fill="x"); self.device_select.bind("<<ComboboxSelected>>",self.choose_device)
        self.plabel=ttk.Label(f,text="Package: none"); self.plabel.pack(anchor="w")
        actions=ttk.Frame(f); actions.pack(fill="x",pady=10)
        ttk.Button(actions,text="Back up installed apps",command=self.backup_apps).pack(side="left")
        ttk.Button(actions,text="Restore APKs",command=self.restore_apps).pack(side="left",padx=6)
        ttk.Button(actions,text="Verify package",command=self.verify).pack(side="left")
        self.flashbtn=ttk.Button(actions,text="Flash verified package",command=self.flash,state="disabled"); self.flashbtn.pack(side="left",padx=8)
        ttk.Label(f,text="Verbose activity log").pack(anchor="w")
        self.out=tk.Text(f,height=22,wrap="word",state="disabled"); self.out.pack(fill="both",expand=True)
        ttk.Label(f,text="Export Contacts as VCF to Downloads before backup. APK restore does not restore private app data or login sessions; raw flashing may erase data.").pack(anchor="w",pady=(8,0))
    def log(self,s):
        self.out.configure(state="normal"); self.out.insert("end",str(s).rstrip()+"\n"); self.out.see("end"); self.out.configure(state="disabled")
    def post_ui(self, callback):
        self.ui_queue.put(callback)

    def log_async(self, message):
        self.post_ui(lambda value=str(message): self.log(value))

    def _drain_ui_queue(self):
        while True:
            try:
                callback = self.ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                callback()
            except Exception as error:
                self.log("UI callback error: " + str(error))
        self.after(50, self._drain_ui_queue)
    def refresh(self):
        self.device=None; self.verified=None; self.flashbtn.configure(state="disabled"); found=[]
        if shutil.which("adb"):
            rc,out=run(["adb","devices","-l"]); self.log("adb devices -l\n"+out)
            for line in out.splitlines()[1:]:
                a=line.split()
                if len(a)>1 and a[1]=="device":
                    serial=a[0]
                    def prop(k):
                        try:return run(["adb","-s",serial,"shell","getprop",k])[1].strip().splitlines()[0]
                        except Exception:return "unknown"
                    found.append({"serial":serial,"mode":"adb","model":prop("ro.product.model"),"product":prop("ro.product.device"),"version":prop("ro.build.version.release")})
        if shutil.which("fastboot"):
            rc,out=run(["fastboot","devices"]); self.log("fastboot devices\n"+out)
            for line in out.splitlines():
                a=line.split()
                if a:
                    serial=a[0]
                    _,p=run(["fastboot","-s",serial,"getvar","product"])
                    _,u=run(["fastboot","-s",serial,"getvar","unlocked"])
                    found.append({"serial":serial,"mode":"fastboot","product":var(p,"product"),"unlocked":var(u,"unlocked")})
        self.devices=found
        self.device_select.configure(values=[d["serial"]+" ("+d["mode"]+") "+d.get("model",d.get("product","")) for d in found])
        if found:
            self.device_select.current(0); self.choose_device()
        else:
            self.device=None; self.dlabel.configure(text="Device: none")
        self.state()
    def choose_device(self,event=None):
        i=self.device_select.current()
        if 0 <= i < len(self.devices):
            self.device=self.devices[i]
            self.dlabel.configure(text="Device: "+json.dumps(self.device))
            self.log("Selected device; confirm serial and model on the physical device.")
        self.state()
    def restore_storage(self):
        """Restore known shared folders without deleting unrelated device files."""
        if not self.device or self.device.get("mode")!="adb":
            messagebox.showerror("Storage restore","Select an authorized ADB device in normal Android mode."); return
        selected=filedialog.askdirectory(title="Select a Koronos shared-storage backup folder")
        if not selected:return
        root=Path(selected).resolve()
        try:
            manifest=json.loads((root/"backup-manifest.json").read_text(encoding="utf-8"))
            if manifest.get("schema")!="KORONOS-ANDROID-SHARED-BACKUP-1":raise ValueError("Unsupported shared-storage backup manifest")
        except Exception as e:
            messagebox.showerror("Storage restore","Invalid backup: "+str(e)); return
        if not messagebox.askyesno("Restore shared storage","Copy backed-up folders to /sdcard? Same-named files may be overwritten; other files are not deleted. Import Contacts VCF manually afterward. Continue?"):return
        serial=self.device["serial"]
        allowed=("DCIM","Pictures","Movies","Music","Documents","Download")
        def work():
            for folder in allowed:
                meta=manifest.get("folders",{}).get(folder,{})
                source=(root/folder).resolve()
                if meta.get("status")!="copied" or root not in source.parents or not source.is_dir():continue
                rc,out=run(["adb","-s",serial,"push",str(source),"/sdcard/"+folder],300)
                self.log_async(folder+": "+("restored" if rc==0 else "failed")+" "+out)
            self.log_async("Shared-storage restore pass finished. Import Contacts VCF manually in the Contacts app.")
        threading.Thread(target=work,daemon=True).start()

    def backup_storage(self):
        """Copy user-accessible shared folders, including a Contacts VCF exported to Downloads."""
        if not self.device or self.device.get("mode")!="adb":
            messagebox.showerror("Storage backup","Select an authorized ADB device in normal Android mode."); return
        dest=filedialog.askdirectory(title="Choose shared-storage backup destination")
        if not dest:return
        device=dict(self.device)
        def work():
            root=Path(dest)/("koronos-storage-backup-"+re.sub(r"[^A-Za-z0-9._-]","_",device["serial"]))
            root.mkdir(parents=True,exist_ok=True)
            results={}
            for folder in ("DCIM","Pictures","Movies","Music","Documents","Download"):
                target=root/folder
                rc,out=run(["adb","-s",device["serial"],"pull","/sdcard/"+folder,str(target)],300)
                results[folder]={"status":"copied" if rc==0 else "unavailable-or-failed","details":out[-2000:]}
                self.log_async(folder+": "+results[folder]["status"])
            manifest={"schema":"KORONOS-ANDROID-SHARED-BACKUP-1","created_utc":datetime.now(timezone.utc).isoformat(),
                      "source_device":{k:device.get(k) for k in ("serial","model","product","version")},
                      "scope":"user-accessible shared storage only; protected app-private data is not included",
                      "folders":results}
            (root/"backup-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
            self.log_async("Shared-storage backup finished: "+str(root)+". Import any exported Contacts VCF manually after upgrade.")
        threading.Thread(target=work,daemon=True).start()

    def backup_apps(self):
        """Save third-party APK/split APK files and an inventory, not private app data."""
        if not self.device or self.device.get("mode")!="adb":
            messagebox.showerror("App backup","Select an authorized ADB device in normal Android mode."); return
        dest=filedialog.askdirectory(title="Choose app backup destination")
        if not dest:return
        device=dict(self.device)
        def work():
            try:
                root=Path(dest)/("koronos-app-backup-"+re.sub(r"[^A-Za-z0-9._-]","_",device["serial"]))
                apk_root=root/"apks"; apk_root.mkdir(parents=True,exist_ok=True)
                rc,out=run(["adb","-s",device["serial"],"shell","pm","list","packages","-3"])
                if rc:raise RuntimeError("Package inventory failed: "+out)
                packages=sorted({line.strip().removeprefix("package:") for line in out.splitlines() if line.strip().startswith("package:")})
                entries=[]
                for package in packages:
                    safe=re.sub(r"[^A-Za-z0-9._-]","_",package)
                    folder=apk_root/safe; folder.mkdir(parents=True,exist_ok=True)
                    rc,paths=run(["adb","-s",device["serial"],"shell","pm","path",package])
                    remote=[line.split(":",1)[1].strip() for line in paths.splitlines() if line.strip().startswith("package:")]
                    saved=[]; errors=[]
                    if rc==0:
                        for index,remote_path in enumerate(remote):
                            target=folder/(Path(remote_path).name or ("split-"+str(index)+".apk"))
                            code,result=run(["adb","-s",device["serial"],"pull",remote_path,str(target)],300)
                            if code==0 and target.is_file():saved.append(str(target.relative_to(root)).replace("\\","/"))
                            else:errors.append(result or ("pull failed: "+remote_path))
                    else:errors.append(paths)
                    entries.append({"package":package,"apk_files":saved,"status":"complete" if saved and not errors else "partial" if saved else "failed","errors":errors})
                    self.log_async(package+": saved "+str(len(saved))+" APK file(s)")
                manifest={"schema":"KORONOS-ANDROID-APP-BACKUP-1","created_utc":datetime.now(timezone.utc).isoformat(),
                          "source_device_serial":device["serial"],"scope":"third-party APKs and package inventory only; app-private data and login sessions are not included",
                          "packages":entries}
                (root/"app-inventory.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
                self.log_async("App backup complete: "+str(root)+". Private app data is not included.")
            except Exception as e:self.log_async("App backup failed: "+str(e))
        threading.Thread(target=work,daemon=True).start()

    def restore_apps(self):
        """Reinstall previously backed-up APKs after validating every package path."""
        if not self.device or self.device.get("mode")!="adb":
            messagebox.showerror("Restore apps","Select an authorized ADB device in normal Android mode."); return
        selected=filedialog.askdirectory(title="Select a Koronos app backup folder")
        if not selected:return
        root=Path(selected).resolve()
        try:
            manifest=json.loads((root/"app-inventory.json").read_text(encoding="utf-8"))
            if manifest.get("schema")!="KORONOS-ANDROID-APP-BACKUP-1":raise ValueError("Unsupported app backup manifest")
        except Exception as e:
            messagebox.showerror("Restore apps","Invalid backup: "+str(e)); return
        if not messagebox.askyesno("Restore apps","Reinstall backed-up APKs? App-private data and login sessions are not restored. Continue?"):return
        serial=self.device["serial"]
        def work():
            for item in manifest.get("packages",[]):
                paths=[]
                for relative in item.get("apk_files",[]):
                    candidate=(root/relative).resolve()
                    if root not in candidate.parents or not candidate.is_file() or candidate.suffix.lower()!=".apk":
                        self.log_async(str(item.get("package","?"))+": unsafe or missing APK path; skipped"); paths=[]; break
                    paths.append(str(candidate))
                if not paths:continue
                command=["adb","-s",serial,"install","-r",paths[0]] if len(paths)==1 else ["adb","-s",serial,"install-multiple","-r",*paths]
                rc,out=run(command,300)
                self.log_async(str(item.get("package","?"))+": "+("installed" if rc==0 else "failed")+" "+out)
            self.log_async("APK restore pass finished. Import exported Contacts VCF manually; private app data is not restored.")
        threading.Thread(target=work,daemon=True).start()

    def select(self):
        p=filedialog.askopenfilename(filetypes=[("Firmware manifest","*.json")])
        if p:self.package=Path(p).resolve(); self.plabel.configure(text="Package: "+str(self.package)); self.verified=None; self.state()
    def verify(self):
        self.verified=None; self.state()
        try:
            if not self.package:raise ValueError("Select a firmware manifest")
            m=json.loads(self.package.read_text(encoding="utf-8"))
            if m.get("schema")!="KORONOS-OEM-FIRMWARE-1":raise ValueError("Unsupported firmware manifest schema")
            trust=json.loads(TRUST.read_text(encoding="utf-8"))
            keys={x.lower() for x in trust.get("approved_key_sha256",[]) if re.fullmatch(r"[0-9a-fA-F]{64}",x)}
            if not keys:raise ValueError("No OEM signing keys are pinned; flashing is disabled by default")
            checked=[]; base=self.package.parent
            for item in m.get("partitions",[]):
                part=item.get("partition","")
                if part not in ALLOWED:raise ValueError("Partition blocked by safety policy: "+part)
                img=child(base,item["image"]); sig=child(base,item["signature"]); key=child(base,item["public_key"])
                if not all(x.is_file() for x in (img,sig,key)):raise ValueError("Package is incomplete")
                if sha(img)!=item.get("sha256","").lower():raise ValueError("Image hash mismatch: "+part)
                if sha(key) not in keys:raise ValueError("OEM public key is not locally pinned")
                rc,out=run(["openssl","dgst","-sha256","-verify",str(key),"-signature",str(sig),str(img)])
                if rc or "Verified OK" not in out:raise ValueError("OEM signature invalid: "+part)
                checked.append({"partition":part,"image":str(img)})
            if not checked:raise ValueError("No flashable partitions in manifest")
            self.manifest=m; self.verified=checked
            self.log("VERIFIED: "+m["product"]+"; "+", ".join(x["partition"] for x in checked))
            self.state()
        except Exception as e:self.log("VERIFY FAILED: "+str(e)); messagebox.showerror("Verification failed",str(e))
    def state(self):
        ok=bool(self.device and self.device.get("mode")=="fastboot" and self.device.get("unlocked","").lower() in ("yes","true","1") and self.verified and self.device.get("product")==self.manifest.get("product"))
        self.flashbtn.configure(state="normal" if ok else "disabled")
        if self.verified and not ok:self.log("Flash disabled: exact product match and already-unlocked fastboot device are required.")
    def flash(self):
        if not self.verified:return
        # Revalidate package bytes and the live USB device immediately before writes.
        self.verify()
        if not self.verified:return
        try:
            rc,listed=run(["fastboot","devices"])
            if self.device["serial"] not in [line.split()[0] for line in listed.splitlines() if line.split()]:
                raise RuntimeError("Selected fastboot device is no longer connected")
            _,product_out=run(["fastboot","-s",self.device["serial"],"getvar","product"])
            _,unlock_out=run(["fastboot","-s",self.device["serial"],"getvar","unlocked"])
            if var(product_out,"product")!=self.manifest["product"] or var(unlock_out,"unlocked").lower() not in ("yes","true","1"):
                raise RuntimeError("Device product/unlock state changed; refusing to flash")
        except Exception as e:
            self.log("PRE-FLASH CHECK FAILED: "+str(e)); messagebox.showerror("Pre-flash check failed",str(e)); return
        if not messagebox.askyesno("Confirm","Flashing can erase data. Confirm OEM-authorized unlock and verified backup. Continue?"):return
        self.flashbtn.configure(state="disabled")
        def work():
            try:
                for x in self.verified:
                    self.log_async("fastboot flash "+x["partition"])
                    rc,out=run(["fastboot","-s",self.device["serial"],"flash",x["partition"],x["image"]]); self.log_async(out)
                    if rc:raise RuntimeError("fastboot failed: "+x["partition"])
                self.log_async("Flash commands completed. Reboot and verify the device.")
                self.post_ui(lambda:messagebox.showinfo("Complete","Commands completed; verify boot and data on device."))
            except Exception as e:self.log_async("FLASH ERROR: "+str(e)); self.post_ui(lambda message=str(e):messagebox.showerror("Flash error",message))
            finally:self.post_ui(self.refresh)
        threading.Thread(target=work,daemon=True).start()

if __name__=="__main__":App().mainloop()
