import datetime as dt
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook


MODULE_PATH = Path(__file__).parents[1] / "stocks-to-read-ui" / "generate_scheme_holdings_data.py"
SPEC = importlib.util.spec_from_file_location("generate_scheme_holdings_data", MODULE_PATH)
gh = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(gh)


class SchemeHoldingsDataTests(unittest.TestCase):
    def build_workbook(self, path: Path) -> None:
        workbook = Workbook()
        trust = workbook.active
        trust.title = "TRUSTMF"
        carnelian = workbook.create_sheet("Carnelian")

        for sheet, title in (
            (trust, "TRUSTMF Small Cap Fund"),
            (carnelian, "Carnelian Small Cap Fund"),
        ):
            sheet.cell(2, 1, title)
            sheet.append([])
            sheet.append([])
            sheet.append([
                "Security", "ISIN", "Industry",
                dt.datetime(2026, 9, 1), dt.datetime(2026, 10, 1), dt.datetime(2026, 11, 1),
            ])

        trust.append(["Unchanged Limited", "INE000000001", "Banks", 100, 100, 125])
        trust.append(["Exited Limited", "INE000000002", "Industrials", 50, 0, 0])
        carnelian.append(["Launch Limited", "INE000000003", "Finance", None, None, 75])
        workbook.save(path)

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.workbook_path = Path(self.folder.name) / "small_cap_holdings.xlsx"
        self.build_workbook(self.workbook_path)
        self.payload = gh.build_dataset(
            self.workbook_path,
            dt.datetime(2026, 12, 14, tzinfo=dt.timezone.utc),
        )

    def tearDown(self):
        self.folder.cleanup()

    def test_available_months_do_not_include_prelaunch_blanks(self):
        self.assertEqual(
            self.payload["schemes"]["Carnelian"]["availableMonths"],
            ["2026-11"],
        )
        holding = self.payload["schemes"]["Carnelian"]["holdings"][0]
        self.assertIsNone(holding["quantities"]["2026-09"])
        self.assertIsNone(holding["quantities"]["2026-10"])

    def test_zero_holding_is_preserved(self):
        holding = next(
            item
            for item in self.payload["schemes"]["TRUSTMF"]["holdings"]
            if item["isin"] == "INE000000002"
        )
        self.assertEqual(holding["quantities"]["2026-10"], 0)

    def test_full_time_series_includes_unchanged_quantities(self):
        holding = next(
            item
            for item in self.payload["schemes"]["TRUSTMF"]["holdings"]
            if item["isin"] == "INE000000001"
        )
        self.assertEqual(
            holding["quantities"],
            {"2026-09": 100, "2026-10": 100, "2026-11": 125},
        )
        self.assertEqual(
            self.payload["schemes"]["TRUSTMF"]["availableMonths"],
            ["2026-09", "2026-10", "2026-11"],
        )

    def test_writer_creates_json_and_local_file_fallback(self):
        output = Path(self.folder.name) / "scheme_holdings_data.json"
        javascript = gh.write_dataset(self.payload, output)
        self.assertTrue(output.is_file())
        self.assertTrue(javascript.is_file())
        self.assertTrue(
            javascript.read_text(encoding="utf-8").startswith(
                "window.SCHEME_HOLDINGS_DATA = {"
            )
        )

    def test_normalized_input_matches_workbook_input(self):
        normalized = Path(self.folder.name) / "normalized.json"
        normalized.write_text(
            json.dumps({
                "source": "small_cap_holdings.xlsx",
                "months": ["2026-09", "2026-10", "2026-11"],
                "scheme_definitions": [
                    {"key": "trust", "output_name": "TRUSTMF", "display_name": "TRUSTMF Small Cap Fund"},
                    {"key": "carnelian", "output_name": "Carnelian", "display_name": "Carnelian Small Cap Fund"},
                ],
                "matrix": [
                    {"scheme_key": "trust", "security": "Unchanged Limited", "isin": "INE000000001", "industry": "Banks", "quantities": {"2026-09": 100, "2026-10": 100, "2026-11": 125}},
                    {"scheme_key": "trust", "security": "Exited Limited", "isin": "INE000000002", "industry": "Industrials", "quantities": {"2026-09": 50, "2026-10": 0, "2026-11": 0}},
                    {"scheme_key": "carnelian", "security": "Launch Limited", "isin": "INE000000003", "industry": "Finance", "quantities": {"2026-09": None, "2026-10": None, "2026-11": 75}},
                ],
            }),
            encoding="utf-8",
        )
        payload = gh.build_dataset(
            normalized,
            dt.datetime(2026, 12, 14, tzinfo=dt.timezone.utc),
        )
        self.assertEqual(payload, self.payload)


if __name__ == "__main__":
    unittest.main()
