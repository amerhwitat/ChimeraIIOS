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
  self.assertIn("uname",data["native_builtins"])
  self.assertIn("shell-language parsing",data["not_supported"])
 def test_aliases(self):
  self.assertEqual(runtime.resolve("dir")[0],"ls")
  self.assertEqual(runtime.resolve("Get-Content")[0],"cat")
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
 def test_missing_provider_fails_closed(self):
  self.assertEqual(runtime.run_command("no-such-koronos-command-xyz",[]),127)
 def test_no_shell_true(self):
  self.assertNotIn("shell=True",SCRIPT.read_text(encoding="utf-8"))
if __name__=="__main__": unittest.main()
