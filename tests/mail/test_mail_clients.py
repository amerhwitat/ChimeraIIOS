import json, os, subprocess, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/"apps/mail-clients.json"
ICON_MAP=ROOT/"desktop/applications/w2k-shell-icon-map.json"
SCRIPT=ROOT/"tools/mail/koronos-mail"
class MailClientTests(unittest.TestCase):
 def test_open_source_clients_have_packages_and_licenses(self):
  d=json.loads(CATALOG.read_text())
  ids={x["id"] for x in d["clients"]}
  self.assertTrue({"thunderbird","evolution","geary","claws-mail","kmail"}<=ids)
  for app in d["clients"]:
   self.assertTrue(app["license"])
   self.assertTrue(app["upstream"].startswith("https://"))
   self.assertTrue(all(app["packages"].get(x) for x in ("debian","fedora","arch")))
 def test_outlook_express_is_honest_compatibility_alias(self):
  d=json.loads(CATALOG.read_text())
  p=d["profiles"]["outlook-express"]
  self.assertEqual(p["client"],"thunderbird")
  self.assertTrue(any("not Microsoft Outlook" in x for x in p["limitations"]))
  self.assertIn("POP3",p["supported_protocols"])
 def test_list_and_dry_run(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); catalog=root/"mail-clients.json"; catalog.write_text(CATALOG.read_text())
   marker=root/"apt-was-run"; fake=root/"apt-get"
   fake.write_text("#!/bin/sh\ntouch "+str(marker)+"\n"); fake.chmod(0o755)
   env=os.environ.copy(); env["KORONOS_MAIL_CATALOG"]=str(catalog); env["PATH"]=td+os.pathsep+env.get("PATH","")
   listed=subprocess.run(["bash",str(SCRIPT),"list"],env=env,capture_output=True,text=True)
   self.assertEqual(listed.returncode,0,listed.stderr); self.assertIn("thunderbird",listed.stdout)
   # CI runners for this workflow use Ubuntu; /etc/os-release selects apt-get.
   dry=subprocess.run(["bash",str(SCRIPT),"install","thunderbird","--dry-run"],env=env,capture_output=True,text=True)
   self.assertEqual(dry.returncode,0,dry.stderr)
   self.assertIn("apt-get install",dry.stdout)
   self.assertFalse(marker.exists())
   cancelled=subprocess.run(["bash",str(SCRIPT),"install","thunderbird"],env=env,input="n\n",capture_output=True,text=True)
   self.assertEqual(cancelled.returncode,0,cancelled.stderr)
   self.assertFalse(marker.exists())
   approved=subprocess.run(["bash",str(SCRIPT),"install","thunderbird","--yes"],env=env,capture_output=True,text=True)
   self.assertEqual(approved.returncode,0,approved.stderr)
   self.assertTrue(marker.exists())
 def test_each_client_has_a_tryexec_guarded_desktop_launcher(self):
  for app in ("thunderbird","evolution","geary","claws-mail","kmail"):
   entry=(ROOT/"desktop/applications"/(app+".desktop")).read_text()
   self.assertIn("TryExec="+app,entry)
   self.assertIn("Exec=koronos-mail launch "+app,entry)
 def test_windows_2000_shell_icon_roles_map_to_open_themes(self):
  d=json.loads(ICON_MAP.read_text())
  roles={x["role"] for x in d["icons"]}
  self.assertTrue({"my-computer","my-documents","network-neighborhood","recycle-bin-empty","outlook-express","control-panel","notepad","shortcut"}<=roles)
  self.assertTrue(d["theme_fallback_order"])
  self.assertGreaterEqual(len(roles),50)
  self.assertTrue({"speaker","battery-meter","inbox","start-menu","network-neighborhood"}<=roles)
if __name__=="__main__": unittest.main()
