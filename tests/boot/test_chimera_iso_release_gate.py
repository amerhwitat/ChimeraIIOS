"""Regression tests that prevent publishing an ISO without real userspace evidence."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/chimera-full-iso.yml"

class ChimeraIsoReleaseGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text(encoding="utf-8")

    def test_all_three_targets_use_real_trace_verifier(self):
        self.assertIn("id: userspace_gate", self.text)
        for target in ("live", "installer", "recovery"):
            self.assertIn(f'for target in live installer recovery', self.text)
            self.assertIn(f'python3 tests/boot/verify-userspace-handoff.py "$target" "$trace"', self.text)
        self.assertIn("verify-userspace-handoff.py", self.text)

    def test_release_requires_runtime_gate_and_explicit_approval(self):
        release = self.text.split("      - name: Publish validated ISO candidate to GitHub Releases", 1)[1]
        condition = next(line for line in release.splitlines() if line.strip().startswith("if:"))
        self.assertIn("steps.userspace_gate.outputs.accepted == 'true'", condition)
        self.assertIn("vars.CHIMERA_RELEASE_ACCEPTANCE_APPROVED == 'true'", condition)

    def test_release_requires_production_ready_manifests_for_all_targets(self):
        self.assertIn("id: production_gate", self.text)
        self.assertIn("steps.production_gate.outputs.ready == 'true'", self.text)
        self.assertIn('data.get("production_ready") is True', self.text)
        self.assertIn('data.get("payload_kind") != "ring3-readiness-probe"', self.text)
        self.assertIn('not data.get("limitations")', self.text)

    def test_unverified_handoff_keeps_build_reviewable_but_blocks_release(self):
        self.assertIn('echo "accepted=$accepted" >> "$GITHUB_OUTPUT"', self.text)
        self.assertIn("no release will be published", self.text)
        self.assertIn("name: Upload target-specific userspace acceptance traces", self.text)

    def test_full_iso_runs_same_image_through_six_case_bios_uefi_matrix(self):
        self.assertIn("Run six-case BIOS/UEFI matrix on the exact full ISO", self.text)
        self.assertIn('--iso "$GITHUB_WORKSPACE/build/iso/chimera-ii-os.iso"', self.text)
        self.assertIn('--ovmf "$OVMF_PATH"', self.text)
        self.assertIn("chimera-full-iso-six-case-firmware-matrix", self.text)
        self.assertIn('data.get("production_ready") is True', self.text)
        runner = (ROOT / "tools/runtime/check-release-firmware-matrix.py").read_text(encoding="utf-8")
        self.assertIn('"-machine", "pc,accel=tcg"', runner)
        self.assertIn('"-smp", "2"', runner)
        self.assertIn("time.sleep(12)", runner)

    def test_minimal_kernel_matrix_is_not_labelled_as_full_iso_acceptance(self):
        probe = (ROOT / ".github/workflows/koronos-release-firmware-matrix.yml").read_text(encoding="utf-8")
        self.assertIn("Koronos Minimal Kernel Firmware Probe", probe)
        self.assertIn("minimal-kernel-six-case-probe", probe)
        self.assertIn("not the full Chimera image", probe)

if __name__ == "__main__":
    unittest.main()
