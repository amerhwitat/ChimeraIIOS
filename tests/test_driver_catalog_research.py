#!/usr/bin/env python3
"""Offline tests for the driver research catalog's trust boundary."""
import importlib.util
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
MODULE=ROOT/"drivers"/"python"/"catalog_research.py"
spec=importlib.util.spec_from_file_location("catalog_research",MODULE)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class DriverCatalogResearchTests(unittest.TestCase):
    def test_catalog_pins_commit_and_never_claims_qualification(self):
        def fake(path):
            return [{"sha":"a"*40,"commit":{"author":{"date":"2026-12-03T00:00:00Z"},"message":"test commit"}}]
        item=mod.research_source(mod.SOURCES[0],fake)
        self.assertEqual(item["upstream_commit"],"a"*40)
        self.assertIn("/tree/"+"a"*40+"/",item["immutable_source_url"])
        self.assertEqual(item["qualification"],"not-tested")
        self.assertEqual(item["koronos_status"],"reference-only-not-ported")

    def test_rejects_non_immutable_commit_identifier(self):
        def fake(path):
            return [{"sha":"main","commit":{"author":{},"message":"floating ref"}}]
        with self.assertRaises(ValueError):
            mod.research_source(mod.SOURCES[0],fake)

    def test_model_cannot_approve_or_install(self):
        def fake(path):
            return [{"sha":"b"*40,"commit":{"author":{},"message":"metadata"}}]
        item=mod.research_source(mod.SOURCES[0],fake)
        self.assertEqual(item["model_review"]["rnn"],"not-configured")
        self.assertEqual(item["model_review"]["llm"],"not-configured")
        self.assertEqual(item["qualification"],"not-tested")

if __name__=="__main__":
    unittest.main()
