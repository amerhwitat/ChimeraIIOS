import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "userspace" / "i18n"))
from koronos_locale import load_utf8_json, resolve_locale


class LocaleTests(unittest.TestCase):
    def test_arabic_defaults_rtl(self):
        p = resolve_locale("ar_JO")
        self.assertEqual(p.direction, "rtl")
        self.assertEqual(p.script, "Arab")

    def test_hebrew_and_persian_are_rtl(self):
        self.assertTrue(resolve_locale("he-IL").is_rtl)
        self.assertTrue(resolve_locale("fa-IR").is_rtl)

    def test_latin_defaults_ltr(self):
        self.assertEqual(resolve_locale("en-US").direction, "ltr")

    def test_explicit_direction_override(self):
        self.assertEqual(resolve_locale("ar", "ltr").direction, "ltr")

    def test_invalid_direction_rejected(self):
        with self.assertRaises(ValueError):
            resolve_locale("ar", "sideways")

    def test_utf8_json_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ar.json"
            path.write_text(json.dumps({"hello": "مرحبا"}, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(load_utf8_json(path)["hello"], "مرحبا")

    def test_non_object_catalog_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text('["not", "an", "object"]', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_utf8_json(path)


if __name__ == "__main__":
    unittest.main()
