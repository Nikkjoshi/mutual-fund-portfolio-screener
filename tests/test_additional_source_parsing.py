"""Reconcile LIC, BOI and Union parsing to unchanged official AMC workbooks.

Purpose: verify financial rows, source corrections and unavailable history.
Input: AMC_VALIDATION_ROOT pointing to adapter_validation/{fund}/{month}/*.xlsx.
Output: unittest results; temporary manifests only.
Run: AMC_VALIDATION_ROOT=/path/to/adapter_validation python3 -m unittest discover -s tests -p test_additional_source_parsing.py
"""

import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch
import warnings

import openpyxl

import build_consolidated_holdings_workbook as parser


MONTHS = ["2026-08", "2026-09", "2026-10", "2026-11"]
COUNTS = {"lic": [56, 55, 48, 38], "boi": [87, 85, 82, 83], "union": [79, 84, 81, 77]}
SOURCE_COLUMNS = {"lic": ("LEESCF", 3, 5, 7, 2), "boi": ("YB34", 3, 5, 7, 2), "union": ("Small Cap", 4, 6, 8, 3)}
VALIDATION_ROOT = os.environ.get("AMC_VALIDATION_ROOT")


@unittest.skipUnless(VALIDATION_ROOT, "Set AMC_VALIDATION_ROOT to verified original AMC files")
class OriginalAMCParsingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(VALIDATION_ROOT)
        cls.schemes = [s for s in parser.SCHEMES if s.key in COUNTS]
        if len(cls.schemes) != 3:
            raise AssertionError("The parser must contain LIC, BOI and Union definitions")
        cls.by_key = {scheme.key: scheme for scheme in cls.schemes}

    def path_for(self, key, month):
        paths = list((self.root / key / month).glob("*.xlsx"))
        self.assertEqual(len(paths), 1)
        return paths[0]

    def source_rows(self, key, month):
        sheet, isin_column, quantity_column, percent_column, label_column = SOURCE_COLUMNS[key]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            workbook = openpyxl.load_workbook(self.path_for(key, month), read_only=True, data_only=True)
        try:
            active = False
            rows = {}
            for number, row in enumerate(workbook[sheet].iter_rows(values_only=True), start=1):
                label = str(row[label_column - 1] or "").strip()
                if "equity & equity related" in label.casefold():
                    active = True
                    continue
                if active and "unlisted" in label.casefold():
                    break
                isin = str(row[isin_column - 1] or "").strip()
                if active and re.fullmatch(r"IN[A-Z0-9]{10}", isin):
                    self.assertNotIn(isin, rows)
                    rows[isin] = (number, row[quantity_column - 1], row[percent_column - 1])
            return rows
        finally:
            workbook.close()

    def extracted(self, key, month):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            return parser.extract_scheme_file(self.path_for(key, month), self.by_key[key], month, "official AMC", Path(tempfile.gettempdir()))

    def write_manifests(self, staging):
        for month in MONTHS:
            folder = staging / month
            folder.mkdir()
            results = []
            for scheme in self.schemes:
                original = self.path_for(scheme.key, month)
                source_folder = folder / scheme.folder
                source_folder.mkdir()
                copied = source_folder / original.name
                shutil.copy2(original, copied)
                results.append({"fund": scheme.display_name, "status": "downloaded",
                                "path": str(copied), "source_page": "official AMC",
                                "sha256": hashlib.sha256(copied.read_bytes()).hexdigest()})
            (folder / "manifest.json").write_text(json.dumps({"results": results}))

    def test_all_twelve_counts_quantities_percentages_and_source_rows(self):
        total = 0
        for key, expected in COUNTS.items():
            for month, count in zip(MONTHS, expected):
                with self.subTest(key=key, month=month):
                    extracted = self.extracted(key, month)
                    source = self.source_rows(key, month)
                    self.assertEqual(len(source), count)
                    self.assertEqual(len(extracted), count)
                    self.assertEqual({row["isin"] for row in extracted}, set(source))
                    for row in extracted:
                        source_row, quantity, percent = source[row["isin"]]
                        self.assertEqual(row["source_row"], source_row)
                        self.assertEqual(row["quantity"], quantity)
                        source_percent = float(str(percent).replace("%", "")) / 100 if isinstance(percent, str) and "%" in percent else float(percent)
                        self.assertAlmostEqual(row["portfolio_pct"], source_percent * self.by_key[key].percent_scale)
                    total += count
        self.assertEqual(total, 855)

    def test_boi_keeps_post_subtotal_heg_holding(self):
        for month, expected_row in (("2026-09", 96), ("2026-10", 93)):
            heg = next(row for row in self.extracted("boi", month) if row["isin"] == "INE0Y9J01020")
            self.assertEqual(heg["source_row"], expected_row)
            self.assertEqual(heg["quantity"], 300000)
            self.assertAlmostEqual(heg["portfolio_pct"], 0.0038)

    def test_boi_repairs_footnote_from_actual_same_scheme_isin_history(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(parser, "SCHEMES", self.schemes):
            staging = Path(folder)
            self.write_manifests(staging)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                records, coverage = parser.extract_months(staging, MONTHS, staging)
            parser.validate_supported_coverage(coverage, MONTHS)
            target = next(row for row in records if row["scheme_key"] == "boi" and row["month"] == "2026-11" and row["isin"] == "INE14UN01029")
            historical_names = {row["security"] for row in records if row["scheme_key"] == "boi" and row["month"] != "2026-11" and row["isin"] == target["isin"]}
            self.assertEqual(historical_names, {"Vidya Wires Limited"})
            self.assertEqual(target["security"], "Vidya Wires Limited")
            self.assertIn("Investment in Repo", target["source_name_issue"])
            self.assertEqual(target["name_resolution"], "Same scheme and ISIN in supplied AMC history")
            self.assertEqual(target["quantity"], 499873)
            self.assertEqual(len(records), 855)

    def test_boi_november_alone_refuses_unverified_name_repair(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(parser, "SCHEMES", [self.by_key["boi"]]):
            staging = Path(folder)
            self.write_manifests(staging)
            with warnings.catch_warnings(), self.assertRaisesRegex(ValueError, "Unresolved source security name"):
                warnings.simplefilter("ignore", UserWarning)
                parser.extract_months(staging, ["2026-11"], staging)

    def test_before_coverage_is_unavailable_and_first_month_has_no_movement(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(parser, "SCHEMES", self.schemes):
            staging = Path(folder)
            self.write_manifests(staging)
            months = ["2026-07", "2026-08"]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                records, coverage = parser.extract_months(staging, months, staging)
            parser.validate_supported_coverage(coverage, months)
            july = [row for row in coverage if row["month"] == "2026-07"]
            self.assertEqual(len(july), 3)
            self.assertTrue(all(row["source_status"] == "outside_coverage" and row["holdings"] is None for row in july))
            model = parser.build_model(records, coverage, months)
            self.assertTrue(model["matrix"])
            self.assertTrue(all(row["quantities"]["2026-07"] is None and row["change_type"] == "Unavailable" and row["quantity_change"] is None for row in model["matrix"]))

    def test_missing_active_month_blocks_publication(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(parser, "SCHEMES", [self.by_key["lic"]]):
            staging = Path(folder)
            self.write_manifests(staging)
            manifest_path = staging / "2026-09" / "manifest.json"
            manifest_path.write_text(json.dumps({"results": [{"fund": self.by_key["lic"].display_name, "status": "not_published", "error": "Not listed"}]}))
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                _, coverage = parser.extract_months(staging, MONTHS, staging)
            with self.assertRaisesRegex(RuntimeError, "LIC MF Small Cap Fund 2026-09"):
                parser.validate_supported_coverage(coverage, MONTHS)

    def test_wrong_month_workbook_is_rejected(self):
        for key in COUNTS:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "statement date"):
                parser.extract_scheme_file(self.path_for(key, "2026-08"), self.by_key[key], "2026-09", "official AMC", Path(tempfile.gettempdir()))


if __name__ == "__main__":
    unittest.main()
