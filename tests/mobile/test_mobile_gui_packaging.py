from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "mobile" / "build-mobile-flash-gui.sh"
GUI = ROOT / "tools" / "mobile" / "chimera-mobile-flash-gui.py"

class MobileGuiPackagingTests(unittest.TestCase):
    def test_build_script_has_check_build_clean_modes(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for mode in ('--check', '--build', '--clean'):
            self.assertIn(mode, source)

    def test_gui_is_packaged_with_its_runtime_helpers(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for helper in ('chimera-mobile-build.py', 'chimera-mobile-flash.sh',
                       'chimera-device-port-scan.py', 'chimera-mobile-upgrade.py',
                       'chimera-mobile-rom-discovery.py'):
            self.assertIn(helper, source)
        self.assertIn('PyInstaller', source)

    def test_security_boundary_is_explicit(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('no OEM/bootloader/Verified Boot/FRP bypass', source)
        self.assertTrue(GUI.is_file())

if __name__ == "__main__":
    unittest.main()
