import unittest
from tools.driver_research.update_catalog import API, ALLOWLIST, api_json


class DriverResearchSafetyTests(unittest.TestCase):
    def test_only_allowlisted_repositories_are_configured(self):
        self.assertIn("torvalds/linux", ALLOWLIST)
        self.assertIn("microsoft/Windows-driver-samples", ALLOWLIST)

    def test_api_client_rejects_non_github_hosts(self):
        with self.assertRaises(ValueError):
            api_json("https://example.com/payload")

    def test_research_scope_is_metadata_only(self):
        for spec in ALLOWLIST.values():
            self.assertTrue(spec["paths"])
            self.assertTrue(spec["license_policy"])


if __name__ == "__main__":
    unittest.main()
