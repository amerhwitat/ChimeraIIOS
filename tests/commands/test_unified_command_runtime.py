import importlib.util, os, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/"tools"/"commands"/"unified_command_runtime.py"
spec=importlib.util.spec_from_file_location("unified_command_runtime",SCRIPT)
runtime=importlib.util.module_from_spec(spec); sys.modules[spec.name]=runtime; spec.loader.exec_module(runtime)
class Tests(unittest.TestCase):
 def test_capabilities_are_explicit(self):
  data=runtime.capabilities()
  self.assertEqual(data["execution_model"],"argv-no-shell")
  self.assertGreater(data["linux_command_catalog_count"],100)
  self.assertIn("uname",data["native_builtins"])
  self.assertIn("Linux-only kernel interfaces on non-Linux hosts",data["not_supported"])
 def test_aliases(self):
  self.assertEqual(runtime.ALIASES["dir"],"ls")
  self.assertEqual(runtime.ALIASES["Get-Content"],"cat")
 def test_status_codes(self):
  self.assertEqual(runtime.builtin("true",[]),0)
  self.assertEqual(runtime.builtin("false",[]),1)
 def test_file_operations(self):
  with tempfile.TemporaryDirectory() as tmp:
   old=Path.cwd(); os.chdir(tmp)
   try:
    Path("a").write_text("Koronos\n",encoding="utf-8")
    self.assertEqual(runtime.builtin("cp",["a","b"]),0)
    self.assertEqual(Path("b").read_text(), "Koronos\n")
    self.assertEqual(runtime.builtin("mv",["b","c"]),0)
    self.assertEqual(runtime.builtin("rm",["c"]),0)
    self.assertFalse(Path("c").exists())
   finally: os.chdir(old)
 def test_linux_catalog_has_real_names(self):
  self.assertTrue({"grep","sed","awk","find","ip","mount","tar","xargs"} <= runtime.LINUX_COMMANDS)
 def test_provider_resolver_does_not_invent_missing_commands(self):
  self.assertEqual(runtime.run_command("no-such-koronos-command-xyz",[],provider="native"),127)
 def test_linux_provider_on_linux_is_explicit(self):
  if sys.platform.startswith("linux"):
   self.assertEqual(runtime.linux_provider("linux"),("native-linux",None))
 def test_no_shell_true(self):
  self.assertNotIn("shell=True",SCRIPT.read_text(encoding="utf-8"))
if __name__=="__main__": unittest.main()
