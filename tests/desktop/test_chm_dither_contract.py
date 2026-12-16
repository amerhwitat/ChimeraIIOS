"""Contract checks for the dependency-free W2K DIB-dither adaptation."""
from pathlib import Path
import unittest
ROOT = Path(__file__).resolve().parents[2]
class ChmDitherBuildContractTests(unittest.TestCase):
    def test_port_is_userspace_and_installed_by_cmake(self):
        cmake=(ROOT/"desktop/native/CMakeLists.txt").read_text()
        build=(ROOT/"tools/build-desktop-binaries.sh").read_text()
        self.assertIn("add_executable(chm-dither",cmake)
        self.assertIn("install(TARGETS chm-dither",cmake)
        self.assertIn('"$OUT/bin/chm-dither" --self-test',build)
    def test_port_has_bounds_checks_and_rgb555_rgb332_contract(self):
        source=(ROOT/"desktop/native/chm-dither-core.cpp").read_text()
        header=(ROOT/"desktop/native/chm-dither.hpp").read_text()
        self.assertIn("source buffer is truncated",source)
        self.assertIn("destination buffer is truncated",source)
        self.assertIn("kBayer4",source)
        self.assertIn("dither_rgb555_to_rgb332",header)
        self.assertIn("rgb332_to_rgb888",header)
    def test_port_documentation_is_explicit_about_external_tables(self):
        doc=(ROOT/"docs/research/W2K_ASM_DITHER_CLEANROOM_PORT.md").read_text()
        self.assertIn("lookup775",doc)
        self.assertIn("does not claim bit-for-bit parity",doc)
        self.assertIn("not linked into the kernel",doc)
if __name__=="__main__": unittest.main()
