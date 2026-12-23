import datetime as dt
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook


MODULE_PATH = Path(__file__).parents[1] / "stocks-to-read-ui" / "generate_portfolio_movement_data.py"
SPEC = importlib.util.spec_from_file_location("generate_portfolio_movement_data", MODULE_PATH)
gm = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(gm)


class PortfolioMovementDataTests(unittest.TestCase):
    def test_coverage_distinguishes_available_and_comparable_schemes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "holdings.xlsx"
            workbook = Workbook()
            trust = workbook.active
            trust.title = "TRUSTMF"
            carnelian = workbook.create_sheet("Carnelian")
            for sheet, title in (
                (trust, "TRUSTMF Small Cap Fund"),
                (carnelian, "Carnelian Small Cap Fund"),
            ):
                sheet.cell(2, 1, title)
                sheet.cell(5, 1, "Security")
                sheet.cell(5, 2, "ISIN")
                sheet.cell(5, 3, "Industry")
                sheet.cell(5, 4, dt.datetime(2026, 9, 1))
                sheet.cell(5, 5, dt.datetime(2026, 10, 1))

            trust.append(["Trust Stock", "INE000000001", "Banks", 100, 125])
            carnelian.append(["Launch Stock", "INE000000002", "Finance", None, 50])
            workbook.save(path)

            payload = gm.build_dataset(path)
            normalized = Path(folder) / "normalized.json"
            normalized.write_text(
                json.dumps({
                    "source": "holdings.xlsx",
                    "months": ["2026-09", "2026-10"],
                    "scheme_definitions": [
                        {"key": "trust", "output_name": "TRUSTMF", "display_name": "TRUSTMF Small Cap Fund"},
                        {"key": "carnelian", "output_name": "Carnelian", "display_name": "Carnelian Small Cap Fund"},
                    ],
                    "matrix": [
                        {"scheme_key": "trust", "security": "Trust Stock", "isin": "INE000000001", "industry": "Banks", "quantities": {"2026-09": 100, "2026-10": 125}},
                        {"scheme_key": "carnelian", "security": "Launch Stock", "isin": "INE000000002", "industry": "Finance", "quantities": {"2026-09": None, "2026-10": 50}},
                    ],
                }),
                encoding="utf-8",
            )
            normalized_payload = gm.build_dataset(normalized)

        self.assertEqual(payload["schemes"], ["TRUSTMF", "Carnelian"])
        self.assertEqual(normalized_payload, payload)
        self.assertEqual(
            payload["schemeCoverage"]["Carnelian"]["availableMonths"],
            ["2026-10"],
        )
        self.assertEqual(payload["comparisonSchemes"]["2026-10"], ["TRUSTMF"])
        self.assertEqual(payload["data"]["2026-10"][0]["net"], 25)


if __name__ == "__main__":
    unittest.main()
