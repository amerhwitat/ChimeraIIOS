import json,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
MANIFEST=ROOT/"services/server-stack/server-profiles.json"
SCRIPT=ROOT/"services/server-stack/chimera-server-stack"
class ServerStackTests(unittest.TestCase):
 def test_opt_in_defaults(self):
  d=json.loads(MANIFEST.read_text()); self.assertFalse(d["defaults"]["installed"]); self.assertFalse(d["defaults"]["enabled"]); self.assertEqual(d["defaults"]["exposed_ports"],[]); self.assertFalse(d["defaults"]["firewall_changes"])
 def test_server_packages_and_james(self):
  d=json.loads(MANIFEST.read_text()); self.assertEqual(d["profiles"]["web"]["packages"]["debian"],["apache2"]); self.assertIn("postfix",d["profiles"]["mail"]["packages"]["debian"]); self.assertIn("dovecot-imapd",d["profiles"]["mail"]["packages"]["debian"]); self.assertEqual(d["profiles"]["apache_james"]["catalog_project"],"james")
 def test_help(self):
  r=subprocess.run(["bash",str(SCRIPT),"--help"],capture_output=True,text=True); self.assertEqual(r.returncode,0,r.stderr); self.assertIn("No firewall",r.stdout)

 def test_examples_are_loopback_only(self):
  base=ROOT/"services/server-stack/examples"
  httpd=(base/"httpd-vhost.conf.example").read_text()
  postfix=(base/"postfix-main.cf.example").read_text()
  dovecot=(base/"dovecot.conf.example").read_text()
  self.assertIn("Listen 127.0.0.1:8080",httpd)
  self.assertIn("inet_interfaces = loopback-only",postfix)
  self.assertIn("listen = 127.0.0.1, ::1",dovecot)
if __name__=="__main__": unittest.main()
