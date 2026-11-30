#!/usr/bin/env python3
import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent
RUNNER = ROOT / "chimera-run"
MANIFEST = ROOT / "os-command-runtime.json"
class RuntimeRegistryTests(unittest.TestCase):
    def test_manifest_schema_and_policy(self):
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], 1)
        self.assertIn("chimera-native", data["providers"])
        self.assertTrue(data["policy"]["do_not_download_or_execute_untrusted_binaries_automatically"])
        for provider in data["providers"].values():
            self.assertTrue(provider["commands"])
            self.assertIn("mode", provider)
    def test_list_commands(self):
        p = subprocess.run([sys.executable, str(RUNNER), "--list"], text=True, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("chimera-run", p.stdout)
        self.assertIn("powershell", p.stdout)
    def test_unknown_command_is_not_found(self):
        p = subprocess.run([sys.executable, str(RUNNER), "definitely-not-a-real-chimera-command-7d9"], text=True, capture_output=True)
        self.assertEqual(p.returncode, 127)
        self.assertIn("command not found", p.stderr)
    def test_mode_validation(self):
        p = subprocess.run([sys.executable, str(RUNNER), "--mode", "mystery", "echo"], text=True, capture_output=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("mode must be", p.stderr)
    def test_native_mode_rejects_foreign_executable(self):
        import os, tempfile
        with tempfile.NamedTemporaryFile() as f:
            f.write(b"MZ" + b"\0" * 126)
            f.flush()
            os.chmod(f.name, 0o755)
            p = subprocess.run([sys.executable, str(RUNNER), "--mode", "native", f.name], text=True, capture_output=True)
            self.assertEqual(p.returncode, 126)
            self.assertIn("not native", p.stderr)
    def test_dos_mz_binary_runs_through_emulator_without_host_exec_bit(self):
        import json, os, tempfile
        with tempfile.TemporaryDirectory() as td:
            capture = Path(td) / "args.json"
            emulator = Path(td) / "dosbox-x"
            emulator.write_text("#!/usr/bin/env python3\nimport json,os,sys\nopen(os.environ['CAPTURE_ARGS'],'w').write(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
            emulator.chmod(0o755)
            program = Path(td) / "GAME.EXE"
            program.write_bytes(b"MZ" + b"\\0" * 126)
            program.chmod(0o644)
            env = dict(os.environ, PATH=td + os.pathsep + os.environ.get("PATH", ""), CAPTURE_ARGS=str(capture))
            p = subprocess.run([sys.executable, str(RUNNER), "--mode", "compat", str(program), "level 2"], env=env, text=True, capture_output=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            args = json.loads(capture.read_text(encoding="utf-8"))
            self.assertEqual(args[0], "-c")
            self.assertIn(str(program.parent), args[1])
            self.assertIn(" -ro", args[1])
            self.assertEqual(args[2:5], ["-c", "c:", "-c"])
            self.assertIn('"GAME.EXE" "level 2"', args[5])

    def test_powershell_command_uses_literal_arguments(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as td:
            capture = Path(td) / "args.json"
            fake = Path(td) / "pwsh"
            fake.write_text("#!/usr/bin/env python3\nimport json,os,sys\nopen(os.environ['CAPTURE_ARGS'],'w').write(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
            fake.chmod(0o755)
            env = dict(os.environ, PATH=td + os.pathsep + os.environ.get("PATH", ""), CAPTURE_ARGS=str(capture))
            p = subprocess.run([sys.executable, str(RUNNER), "--mode", "compat", "Get-ChildItem", "hello world", "a'b"], env=env, text=True, capture_output=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            args = json.loads(capture.read_text(encoding="utf-8"))
            self.assertEqual(args[:3], ["-NoLogo", "-NoProfile", "-NonInteractive"])
            self.assertEqual(args[-1], "& 'Get-ChildItem' 'hello world' 'a''b'")

    def test_windows_cmd_provider_rejects_metacharacters(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as td:
            capture = Path(td) / "args.json"
            fake = Path(td) / "wine"
            fake.write_text("#!/usr/bin/env python3\nimport json,os,sys\nopen(os.environ['CAPTURE_ARGS'],'w').write(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
            fake.chmod(0o755)
            env = dict(os.environ, PATH=td + os.pathsep + os.environ.get("PATH", ""), CAPTURE_ARGS=str(capture))
            p = subprocess.run([sys.executable, str(RUNNER), "--mode", "compat", "ipconfig", "/all&whoami"], env=env, text=True, capture_output=True)
            self.assertEqual(p.returncode, 2)
            self.assertIn("metacharacters", p.stderr)
            self.assertFalse(capture.exists())
class BinaryFormatDispatchTests(unittest.TestCase):
    @staticmethod
    def load_runner():
        import importlib.util
        from importlib.machinery import SourceFileLoader
        loader = SourceFileLoader("chimera_run_test_module", str(RUNNER))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        if spec is None or spec.loader is None:
            raise RuntimeError("unable to load chimera-run source for format tests")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_pe_header_beyond_first_4096_bytes_is_still_pe(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "late-header.exe"
            offset = 0x2000
            data = bytearray(offset + 24)
            data[:2] = b"MZ"
            data[0x3C:0x40] = offset.to_bytes(4, "little")
            data[offset:offset + 4] = b"PE\\0\\0"
            path.write_bytes(data)
            self.assertEqual(self.load_runner().classify(path), "pe-coff")

    def test_universal_macho_endian_variants_are_recognized(self):
        import tempfile
        magics = (
            b"\\xca\\xfe\\xba\\xbe", b"\\xbe\\xba\\xfe\\xca",
            b"\\xca\\xfe\\xba\\xbf", b"\\xbf\\xba\\xfe\\xca",
        )
        with tempfile.TemporaryDirectory() as td:
            module = self.load_runner()
            for index, magic in enumerate(magics):
                path = Path(td) / f"universal-{index}"
                path.write_bytes(magic + b"\\0" * 32)
                self.assertEqual(module.classify(path), "macho")

    def test_elf_machine_uses_declared_endianness_and_class(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "test.elf"
            module = self.load_runner()
            little = bytearray(64)
            little[:4] = b"\\x7fELF"
            little[4:6] = bytes((2, 1))
            little[18:20] = (62).to_bytes(2, "little")
            path.write_bytes(little)
            with patch.object(module.platform, "machine", return_value="x86_64"):
                self.assertEqual(module.classify(path), "elf-native")
            big_foreign = bytearray(little)
            big_foreign[5] = 2
            big_foreign[18:20] = (183).to_bytes(2, "big")
            path.write_bytes(big_foreign)
            with patch.object(module.platform, "machine", return_value="x86_64"):
                self.assertEqual(module.classify(path), "elf-other-architecture")


if __name__ == "__main__":
    unittest.main()
