"""Verify partial history, source identity and onboarding audit preservation.

Input: synthetic disclosures and coverage records. Output: unittest results.
Run: python3 -m unittest discover -s tests -p test_small_cap_expansion.py -v
"""
import dataclasses
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import openpyxl
import build_consolidated_holdings_workbook as bc
import download_monthly_portfolios as dp


class ExpansionTests(unittest.TestCase):
    def test_existing_scheme_launch_and_coverage_are_distinct(self):
        scheme = next(s for s in bc.SCHEMES if s.key == "lic")
        records = [{"month": "2026-08", "scheme_key": "lic", "scheme": scheme.display_name,
                    "security": "Example Limited", "isin": "INE000000001", "industry": "Banks",
                    "quantity": 20, "source_row": 8}]
        model = bc.build_model(records, [], ["2026-07", "2026-08"])
        row = next(r for r in model["matrix"] if r["scheme_key"] == "lic")
        self.assertIsNone(row["quantities"]["2026-07"])
        self.assertEqual(row["change_type"], "Unavailable")
        self.assertIsNone(row["quantity_change"])
        definition = next(s for s in model["scheme_definitions"] if s["key"] == "lic")
        self.assertEqual(definition["launch_month"], "2017-06")
        self.assertEqual(definition["coverage_start_month"], "2026-08")

    def test_required_coverage_starts_at_onboarding(self):
        scheme = next(s for s in bc.SCHEMES if s.key == "lic")
        with mock.patch.object(bc, "SCHEMES", [scheme]):
            bc.validate_supported_coverage([], ["2026-07"])
            with self.assertRaisesRegex(RuntimeError, "2026-08"):
                bc.validate_supported_coverage([], ["2026-07", "2026-08"])

    def test_statement_identity_and_month_are_required(self):
        scheme = next(s for s in bc.SCHEMES if s.key == "lic")
        bc.validate_source_identity([("LIC MF Small Cap Fund", "August 31, 2026")], scheme, "2026-08")
        with self.assertRaisesRegex(ValueError, "identify"):
            bc.validate_source_identity([("LIC MF Large Cap Fund", "August 31, 2026")], scheme, "2026-08")
        with self.assertRaisesRegex(ValueError, "identify"):
            bc.validate_source_identity([("LIC MF Small Cap Fund of Funds", "August 31, 2026")], scheme, "2026-08")
        with self.assertRaisesRegex(ValueError, "date"):
            bc.validate_source_identity([("LIC MF Small Cap Fund", "July 31, 2026")], scheme, "2026-08")

    def test_manifest_single_fund_refresh_preserves_other_schemes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dp.write_manifest(root, "2026-11", [dp.Result("A", "2026-11", "downloaded", "https://a")])
            path = dp.write_manifest(root, "2026-11", [dp.Result("B", "2026-11", "downloaded", "https://b")])
            payload = json.loads(path.read_text())
            self.assertEqual({r["fund"] for r in payload["results"]}, {"A", "B"})

    def test_republished_file_keeps_original_bytes(self):
        class Adapter(dp.Adapter):
            key, display_name, source_page = "sample", "Sample", "https://example.test"
            def find(self, http, year, month):
                return dp.Candidate("https://example.test/source.xlsx", "Report", self.source_page)
        class Http:
            def request(self, url):
                return b"PK\x03\x04new", url, {}
        with tempfile.TemporaryDirectory() as folder:
            existing = Path(folder) / "2026-11/sample/source.xlsx"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(b"original")
            result = dp.run_one(Http(), Adapter(), "2026-11", Path(folder), False)
            self.assertEqual(existing.read_bytes(), b"original")
            self.assertEqual(result.status, "downloaded")
            self.assertNotEqual(result.path, str(existing))


if __name__ == "__main__":
    unittest.main()
