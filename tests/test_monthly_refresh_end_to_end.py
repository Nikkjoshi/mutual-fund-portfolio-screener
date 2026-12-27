"""Exercise the monthly controller without network access or private AMC files.

Purpose: verify shared-source manifests through normalization and both UI datasets.
Input: temporary synthetic multi-AMC XLSX/ZIP disclosures for all 30 schemes.
Output: unittest results; all generated data stays in a temporary replica.
Run: python3 -m unittest discover -s tests -p test_monthly_refresh_end_to_end.py -v
"""

import calendar
import contextlib
import hashlib
import io
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import openpyxl

import build_consolidated_holdings_workbook as holdings
import run_data_refresh as refresh


ROOT = Path(__file__).resolve().parents[1]
MONTHS = ("2026-10", "2026-11")
COUNTS = {"small_cap": 13, "large_cap": 5, "mid_cap": 6, "multi_cap": 6}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_workbook(schemes, month):
    """Model combined workbooks, BOI's Index and explicit/absent quantities."""
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    if schemes[0].folder == "boi":
        index = workbook.create_sheet("Index")
        index.append(["Sheet", "Scheme Name"])
        for scheme in schemes:
            index.append([scheme.sheet_for_month(month), scheme.display_name])
    year, number = map(int, month.split("-"))
    statement = f"{calendar.monthrange(year, number)[1]} {calendar.month_name[number]} {year}"
    for scheme in schemes:
        sheet = workbook.create_sheet(scheme.sheet_for_month(month))
        sheet.append([scheme.display_name])
        sheet.append([f"Monthly portfolio as on {statement}"])
        sheet.append([])
        sheet.append(["Name of Instrument", "ISIN", "Industry", "Quantity",
                      "Market Value", "% to Net Assets"])
        sheet.append(["Equity & Equity Related"])
        for index in range(24):
            if index == 3 and month == MONTHS[0]:
                continue  # A genuine absent holding, not an unavailable month.
            isin = f"INE{index:09d}"
            quantity = 100 + index
            if month == MONTHS[1]:
                if index == 1:
                    quantity += 10
                elif index == 2:
                    quantity = 0  # A disclosed zero must survive normalization.
                elif index == 4:
                    isin = "INE999999999"  # Same name: corporate-action review.
            sheet.append([f"Synthetic Company {index} Limited", isin, "Banks",
                          quantity, 1000 + index, 1.25])
        sheet.append(["Total"])
    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


class MonthlyRefreshEndToEndTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="monthly-e2e-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.site = self.root / "stocks-to-read-ui"
        self.site.mkdir()
        # Real subprocesses execute the shipped parsers/generators, not mocks.
        for source in ROOT.glob("*.py"):
            shutil.copy2(source, self.root / source.name)
        for name in ("generate_portfolio_movement_data.py", "generate_scheme_holdings_data.py"):
            shutil.copy2(ROOT / "stocks-to-read-ui" / name, self.site / name)
        self.downloads = self.root / "downloads"
        self.groups = {}
        for scheme in holdings.SCHEMES:
            if scheme.sheet is not None:
                self.groups.setdefault(scheme.folder, []).append(scheme)
        self.entries = {}
        for month in MONTHS:
            entries = []
            for folder, schemes in self.groups.items():
                data = make_workbook(schemes, month)
                suffix = ".xlsx"
                if folder in {"absl", "dsp"}:
                    buffer = io.BytesIO()
                    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                        archive.writestr("equity_disclosures.xlsx", data)
                        archive.writestr("readme.txt", "Synthetic CI fixture, not AMC data")
                    data = buffer.getvalue()
                    suffix = ".zip"
                path = self.downloads / month / folder / ("portfolio" + suffix)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                entries.append({"fund": schemes[0].source_name(), "status": "downloaded",
                                "path": str(path), "sha256": digest(path),
                                "source_page": "https://amc.invalid/synthetic-ci-fixture"})
            self.entries[month] = entries
            self.write_manifest(month)
        self.originals = self.hash_raw()
        # Assert that even --publish never escapes the isolated replica.
        self.live_originals = {name: digest(ROOT / "stocks-to-read-ui" / name)
                               for name in refresh.UI_OUTPUT_NAMES}
        self.addCleanup(self.assert_real_site_unchanged)

    def assert_real_site_unchanged(self):
        self.assertEqual(self.live_originals, {
            name: digest(ROOT / "stocks-to-read-ui" / name)
            for name in refresh.UI_OUTPUT_NAMES
        })

    def hash_raw(self):
        return {str(path.relative_to(self.downloads)): digest(path)
                for path in self.downloads.rglob("*") if path.is_file()}

    def write_manifest(self, month):
        (self.downloads / month / "manifest.json").write_text(
            json.dumps({"results": self.entries[month]}), encoding="utf-8")

    def run_refresh(self, label, *, base=None, publish=False):
        output = self.root / "outputs" / label
        arguments = ["monthly", "--month", MONTHS[1], "--downloads", str(self.downloads),
                     "--output-dir", str(output), "--skip-download", "--skip-workbook",
                     "--skip-tests"]  # Prevent recursive unittest invocation.
        if base:
            arguments.extend(["--base-normalized", str(base)])
        if publish:
            arguments.append("--publish")
        with mock.patch.object(refresh, "PROJECT_ROOT", self.root):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                result = refresh.main(arguments)
        report = json.loads((output / "refresh_report.json").read_text())
        return result, report, output

    def assert_success(self, result, report):
        self.assertEqual(result, 0, json.dumps(report, indent=2))
        self.assertEqual({key: value["schemes"] for key, value in report["categorySummary"].items()}, COUNTS)
        self.assertEqual(len(report["outputs"]), 3)

    def test_all_categories_shared_sources_prelaunch_zero_and_isin_change(self):
        result, report, output = self.run_refresh("complete")
        self.assert_success(result, report)
        self.assertEqual(report["status"], "ready_for_publication")
        self.assertEqual(len(self.entries[MONTHS[1]]), 13)  # Not 30 downloads.
        self.assertFalse(report["workbookGenerated"])
        model = json.loads((output / "normalized_holdings.json").read_text())
        self.assertEqual(sum(row["parse_status"] == "Parsed" for row in model["coverage"]), 59)
        self.assertNotIn("bandhan", {row["key"] for row in model["scheme_definitions"]})
        carnelian = next(row for row in model["matrix"] if row["scheme_key"] == "carnelian")
        self.assertIsNone(carnelian["quantities"][MONTHS[0]])
        zero = next(row for row in model["normalized"] if row["scheme_key"] == "iti"
                    and row["month"] == MONTHS[1] and row["isin"] == "INE000000002")
        self.assertEqual(zero["quantity"], 0)
        action = next(row for row in model["matrix"] if row["scheme_key"] == "iti"
                      and row["isin"] == "INE999999999")
        self.assertEqual(action["quantities"], {MONTHS[0]: 104, MONTHS[1]: 104})
        self.assertEqual(action["change_type"], "Corporate action review")
        self.assertEqual(action["previous_isin"], "INE000000004")
        history = json.loads((output / "site-data" / refresh.SCHEME_JSON).read_text())
        self.assertEqual({key: len(value["schemes"]) for key, value in history["categories"].items()}, COUNTS)
        iti = history["schemes"]["ITI"]
        unchanged = next(row for row in iti["holdings"] if row["isin"] == "INE000000000")
        self.assertEqual(unchanged["quantities"], {MONTHS[0]: 100, MONTHS[1]: 100})
        text = (output / "site-data" / refresh.MOVEMENT_JS).read_text().strip()
        movement = json.loads(text.removeprefix("window.SCREENER_DATA = ")[:-1])
        self.assertEqual(len(movement["categories"]["small_cap"]["comparisonSchemes"][MONTHS[1]]), 12)
        changes = movement["categories"]["small_cap"]["data"][MONTHS[1]]
        self.assertNotIn("INE000000000", {row["isin"] for row in changes})
        new = next(row for row in changes if row["isin"] == "INE000000003")
        self.assertEqual(new["status"], "new")
        self.assertEqual(new["previousQuantity"], 0)
        exited = next(row for row in changes if row["isin"] == "INE000000002")
        self.assertEqual(exited["status"], "exited")
        self.assertEqual(exited["currentQuantity"], 0)
        self.assertEqual(self.hash_raw(), self.originals)
        self.assertTrue(all(not (self.site / name).exists() for name in refresh.UI_OUTPUT_NAMES))

    def test_incremental_merge_retains_history_and_repeat_is_noop(self):
        result, report, initial = self.run_refresh("initial", publish=True)
        self.assert_success(result, report)
        self.assertEqual(report["status"], "published")
        base = initial / "normalized_holdings.json"
        prior = json.loads(base.read_text())
        site_hashes = {name: digest(self.site / name) for name in refresh.UI_OUTPUT_NAMES}
        result, report, repeated = self.run_refresh("repeat", base=base, publish=True)
        self.assert_success(result, report)
        self.assertEqual(report["refreshedMonths"], [MONTHS[1]])
        self.assertEqual(report["status"], "no_changes")
        self.assertEqual(report["changedOutputs"], [])
        after = json.loads((repeated / "normalized_holdings.json").read_text())
        self.assertEqual([row for row in prior["normalized"] if row["month"] == MONTHS[0]],
                         [row for row in after["normalized"] if row["month"] == MONTHS[0]])
        self.assertEqual(site_hashes, {name: digest(self.site / name) for name in refresh.UI_OUTPUT_NAMES})
        self.assertEqual(self.hash_raw(), self.originals)

    def test_missing_required_sources_block_publish_and_preserve_last_good(self):
        result, report, initial = self.run_refresh("last-good", publish=True)
        self.assert_success(result, report)
        site_hashes = {name: digest(self.site / name) for name in refresh.UI_OUTPUT_NAMES}
        for entry in self.entries[MONTHS[1]]:
            if entry["fund"] in {"Invesco India Smallcap Fund", "Union Small Cap Fund"}:
                entry.update(status="source_error", error="Synthetic cloud acquisition failure")
                entry.pop("path")
        self.write_manifest(MONTHS[1])
        before = self.hash_raw()
        result, report, output = self.run_refresh("incomplete", base=initial / "normalized_holdings.json", publish=True)
        self.assertEqual(result, 1)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["outputs"], [])
        self.assertIn("build_normalized_holdings_dataset", report["error"])
        logs = json.dumps(report["stages"])
        self.assertIn("Invesco India Smallcap Fund", logs)
        self.assertIn("Union Small Cap Fund", logs)
        self.assertIn("incomplete holdings", logs)
        self.assertFalse((output / "normalized_holdings.json").exists())
        self.assertEqual(site_hashes, {name: digest(self.site / name) for name in refresh.UI_OUTPUT_NAMES})
        self.assertEqual(before, self.hash_raw())

    def test_hash_mismatch_in_shared_source_blocks_all_publication(self):
        entry = next(row for row in self.entries[MONTHS[1]] if row["fund"] == "ITI Small Cap Fund")
        entry["sha256"] = "0" * 64
        self.write_manifest(MONTHS[1])
        result, report, _ = self.run_refresh("bad-hash", publish=True)
        self.assertEqual(result, 1)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["outputs"], [])
        self.assertIn("checksum", json.dumps(report["stages"]).lower())
        self.assertTrue(all(not (self.site / name).exists() for name in refresh.UI_OUTPUT_NAMES))

    def test_wrong_statement_month_with_valid_hash_still_blocks_publication(self):
        entry = next(row for row in self.entries[MONTHS[1]] if row["fund"] == "ITI Small Cap Fund")
        path = Path(entry["path"])
        path.write_bytes(make_workbook(self.groups["iti"], MONTHS[0]))
        entry["sha256"] = digest(path)  # Integrity alone is not month identity.
        self.write_manifest(MONTHS[1])
        before = self.hash_raw()
        result, report, _ = self.run_refresh("wrong-month", publish=True)
        self.assertEqual(result, 1)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["outputs"], [])
        self.assertIn("statement date", json.dumps(report["stages"]).lower())
        self.assertTrue(all(not (self.site / name).exists() for name in refresh.UI_OUTPUT_NAMES))
        self.assertEqual(before, self.hash_raw())


if __name__ == "__main__":
    unittest.main()
