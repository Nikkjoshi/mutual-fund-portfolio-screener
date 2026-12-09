import json
import tempfile
import unittest
from pathlib import Path

import download_monthly_portfolios as dp


class FakeHttp:
    def __init__(self, *, text="", data=None):
        self._text = text
        self._data = data

    def text(self, _url, **_kwargs):
        return self._text

    def json(self, _url, **_kwargs):
        return self._data


class DownloaderTests(unittest.TestCase):
    def test_previous_month_crosses_year(self):
        self.assertEqual(dp.previous_month(dp.dt.date(2026, 1, 3)), "2025-12")

    def test_numeric_disclosure_date_matches(self):
        self.assertTrue(dp.date_matches("Report as on 31.10.2026", 2026, 10))
        self.assertFalse(dp.date_matches("Report as on 30.09.2026", 2026, 10))
        self.assertFalse(dp.date_matches("/Content/2026/11/file.xlsx", 2026, 11))

    def test_excel_signatures(self):
        dp.validate_workbook(b"PK\x03\x04rest", "sample.xlsx")
        dp.validate_workbook(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest", "sample.xls")
        with self.assertRaises(dp.SourceError):
            dp.validate_workbook(b"<!doctype html><title>Error</title>", "bad.xlsx")

    def test_invesco_selects_exact_month(self):
        rows = [{"Name": "Invesco India Smallcap Fund", "OctUrl": "https://x.test/oct.xlsx", "NovUrl": ""}]
        found = dp.Invesco().find(FakeHttp(data=rows), 2026, 10)
        self.assertEqual(found.url, "https://x.test/oct.xlsx")
        with self.assertRaises(dp.NotPublished):
            dp.Invesco().find(FakeHttp(data=rows), 2026, 11)

    def test_helios_matches_scheme_and_month(self):
        page = '<a href="https://x/helios-small-cap-fund-monthly-portfolio-as-on-31st-october-2026.xlsx">Download</a>'
        found = dp.Helios().find(FakeHttp(text=page), 2026, 10)
        self.assertIn("october-2026.xlsx", found.url)

    def test_abakkus_embedded_catalog(self):
        catalog = [{"title": "Monthly Portfolio Disclosures", "sections": [{"items": [{
            "title": "Portfolio as on October 31, 2026",
            "downloadUrl": "/uploads/october-2026.xls",
        }]}]}]
        page = f'<script id="verticals-data" type="application/json">{json.dumps(catalog)}</script>'
        found = dp.Abakkus().find(FakeHttp(text=page), 2026, 10)
        self.assertEqual(found.url, "https://www.abakkusmf.com/uploads/october-2026.xls")

    def test_carnelian_nearest_url_fallback(self):
        page = (
            '{"url":"/api/documents/file/smallcap.xlsx?prefix=x\\u0026v=1",'
            '"name":"Monthly_Portfolio_Carnelian Small Cap Fund_November 2026"}'
        )
        found = dp.Carnelian().find(FakeHttp(text=page), 2026, 11)
        self.assertIn("smallcap.xlsx", found.url)
        self.assertIn("&v=1", found.url)

    def test_manifest_records_status(self):
        with tempfile.TemporaryDirectory() as folder:
            path = dp.write_manifest(Path(folder), "2026-11", [
                dp.Result("Fund", "2026-11", "not_published", "https://example.test")
            ])
            payload = json.loads(path.read_text())
            self.assertEqual(payload["summary"]["overall"], "PARTIAL")
            self.assertEqual(payload["summary"]["not_published"], 1)
            self.assertEqual(payload["results"][0]["status"], "not_published")

    def test_summary_distinguishes_complete_partial_and_failed(self):
        complete = [dp.Result("Fund", "2026-11", "downloaded", "https://example.test")]
        self.assertEqual(dp.summarize_results(complete)["overall"], "COMPLETE")

        partial = complete + [
            dp.Result("Other", "2026-11", "source_error", "https://example.test")
        ]
        self.assertEqual(dp.summarize_results(partial)["overall"], "PARTIAL")
        self.assertTrue(dp.summarize_results(partial)["attention_required"])

        failed = [dp.Result("Fund", "2026-11", "source_error", "https://example.test")]
        self.assertEqual(dp.summarize_results(failed)["overall"], "FAILED")


if __name__ == "__main__":
    unittest.main()
