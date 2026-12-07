import pathlib
import unittest

SOURCE = pathlib.Path("desktop/aurora-shell/assets/apps-voiceconnect.js").read_text(encoding="utf-8")

class VoiceConnectLauncherContract(unittest.TestCase):
    def test_launches_the_real_optional_client(self):
        self.assertIn('const CLIENT_URI = "voiceconnect-p2p://"', SOURCE)
        self.assertIn("window.location.href = CLIENT_URI", SOURCE)

    def test_has_an_upstream_installation_fallback(self):
        self.assertIn("https://github.com/amerhwitat/test/tree/feat/voiceconnect-p2p-camera/voiceconnect-p2p", SOURCE)
        self.assertIn("separately installed VoiceConnect package", SOURCE)

    def test_does_not_claim_or_simulate_a_call(self):
        self.assertNotIn("local demo transport", SOURCE)
        self.assertNotIn("Calling ", SOURCE)
        self.assertNotIn("getUserMedia", SOURCE)
        self.assertIn("does not provide call transport", SOURCE)

if __name__ == "__main__":
    unittest.main()
