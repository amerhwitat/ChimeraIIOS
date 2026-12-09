"""Regression tests for fail-closed native command capability reporting."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[2] / "tools/commands/generate_runtime_manifest.py"
SPEC = importlib.util.spec_from_file_location("generate_runtime_manifest", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class NativeAllowlistTests(unittest.TestCase):
    def test_missing_allowlist_is_not_replaced_by_a_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "native-multicall-commands.txt"
            with self.assertRaises(FileNotFoundError):
                MODULE.read_native_allowlist(missing)

    def test_empty_allowlist_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            empty = Path(directory) / "native-multicall-commands.txt"
            empty.write_text("# no native commands declared\\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                MODULE.read_native_allowlist(empty)

    def test_comments_and_blank_lines_are_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            allowlist = Path(directory) / "native-multicall-commands.txt"
            allowlist.write_text("# audited commands\\n\\necho\\nls\\n", encoding="utf-8")
            self.assertEqual(MODULE.read_native_allowlist(allowlist), {"echo", "ls"})


if __name__ == "__main__":
    unittest.main()
