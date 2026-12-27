import argparse
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import build_normalized_holdings_dataset as normalized
import run_data_refresh as refresh


class DataRefreshTests(unittest.TestCase):
    def test_default_portfolio_month_crosses_year(self):
        self.assertEqual(
            refresh.default_portfolio_month(dt.date(2027, 1, 2)),
            "2026-12",
        )

    def test_validate_month_rejects_invalid_calendar_month(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            refresh.validate_month("2026-13")

    def test_available_months_stops_at_target(self):
        with tempfile.TemporaryDirectory() as folder:
            downloads = Path(folder)
            for month in ("2026-09", "2026-10", "2026-11", "2026-12"):
                (downloads / month).mkdir()
            self.assertEqual(
                refresh.available_months(downloads, "2026-11"),
                ["2026-09", "2026-10", "2026-11"],
            )

    def test_scheme_fingerprint_ignores_generation_timestamp(self):
        with tempfile.TemporaryDirectory() as folder:
            first = Path(folder) / "first" / refresh.SCHEME_JSON
            second = Path(folder) / "second" / refresh.SCHEME_JSON
            first.parent.mkdir()
            second.parent.mkdir()
            payload = {"months": ["2026-11"], "schemes": {"Trust": {}}}
            first.write_text(
                json.dumps({**payload, "generatedAt": "2026-12-15T00:00:00Z"}),
                encoding="utf-8",
            )
            second.write_text(
                json.dumps({**payload, "generatedAt": "2026-12-20T00:00:00Z"}),
                encoding="utf-8",
            )
            self.assertEqual(
                refresh.semantic_sha256(first),
                refresh.semantic_sha256(second),
            )

    def test_output_details_detects_semantic_no_change(self):
        with tempfile.TemporaryDirectory() as folder:
            folder_path = Path(folder)
            staged = folder_path / refresh.SCHEME_JSON
            live = folder_path / "live" / refresh.SCHEME_JSON
            live.parent.mkdir()
            staged.write_text(
                '{"generatedAt":"new","months":["2026-11"],"schemes":{}}',
                encoding="utf-8",
            )
            live.write_text(
                '{"generatedAt":"old","months":["2026-11"],"schemes":{}}',
                encoding="utf-8",
            )
            self.assertFalse(refresh.output_details(staged, live)["changed"])

    def test_validate_generated_outputs_requires_category_contract(self):
        import stage_category_scheme_expansion as category_stage
        fixture = category_stage.build_contract_fixture()
        with tempfile.TemporaryDirectory() as folder:
            staged = Path(folder)
            (staged / refresh.MOVEMENT_JS).write_text(
                "window.SCREENER_DATA = "
                + json.dumps(fixture["movement"], ensure_ascii=False, separators=(",", ":"))
                + ";\n",
                encoding="utf-8",
            )
            compact = json.dumps(fixture["holdings"], ensure_ascii=False, separators=(",", ":"))
            (staged / refresh.SCHEME_JSON).write_text(compact + "\n", encoding="utf-8")
            (staged / refresh.SCHEME_JS).write_text(
                "window.SCHEME_HOLDINGS_DATA = " + compact + ";\n", encoding="utf-8"
            )
            refresh.validate_generated_outputs(staged, "2026-10")

            broken = json.loads(json.dumps(fixture["movement"]))
            broken["categories"]["large_cap"]["schemeCoverage"]["ITI Large Cap"]["category"] = "mid_cap"
            (staged / refresh.MOVEMENT_JS).write_text(
                "window.SCREENER_DATA = " + json.dumps(broken) + ";\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(refresh.RefreshError, "not scoped"):
                refresh.validate_generated_outputs(staged, "2026-10")

            broken_holdings = json.loads(json.dumps(fixture["holdings"]))
            broken_holdings["categories"].pop("large_cap")
            broken_holdings["categoryOrder"] = [
                category for category in broken_holdings["categoryOrder"]
                if category != "large_cap"
            ]
            compact = json.dumps(broken_holdings)
            (staged / refresh.MOVEMENT_JS).write_text(
                "window.SCREENER_DATA = "
                + json.dumps(fixture["movement"], ensure_ascii=False, separators=(",", ":"))
                + ";\n",
                encoding="utf-8",
            )
            (staged / refresh.SCHEME_JSON).write_text(compact + "\n", encoding="utf-8")
            (staged / refresh.SCHEME_JS).write_text(
                "window.SCHEME_HOLDINGS_DATA = " + compact + ";\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(refresh.RefreshError, "map every scheme"):
                refresh.validate_generated_outputs(staged, "2026-10")

    def test_merge_requires_complete_coverage_across_categories(self):
        base = {"months": ["2026-09", "2026-10"], "coverage": [], "normalized": []}
        with self.assertRaisesRegex(RuntimeError, "cannot publish an incomplete holdings workbook"):
            normalized.merge_history(base, [], [], ["2026-10"])

    def test_incremental_merge_replaces_refreshed_month(self):
        base = {
            "months": ["2026-09", "2026-10"],
            "coverage": [],
            "normalized": [
                {"month": "2026-09", "scheme_key": "trust", "scheme": "TRUSTMF Small Cap Fund", "security": "Example Limited", "isin": "INE000000001", "industry": "Banks", "quantity": 100, "source_row": 1},
                {"month": "2026-10", "scheme_key": "trust", "scheme": "TRUSTMF Small Cap Fund", "security": "Example Limited", "isin": "INE000000001", "industry": "Banks", "quantity": 120, "source_row": 1},
            ],
        }
        refreshed = [
            {"month": "2026-10", "scheme_key": "trust", "scheme": "TRUSTMF Small Cap Fund", "security": "Example Limited", "isin": "INE000000001", "industry": "Banks", "quantity": 150, "source_row": 1},
        ]
        with mock.patch.object(normalized, "validate_supported_coverage"):
            merged = normalized.merge_history(base, refreshed, [], ["2026-10"])
        row = next(item for item in merged["matrix"] if item["scheme_key"] == "trust")
        self.assertEqual(row["quantities"]["2026-10"], 150)
        self.assertEqual(
            len([item for item in merged["normalized"] if item["month"] == "2026-10"]),
            1,
        )


if __name__ == "__main__":
    unittest.main()
