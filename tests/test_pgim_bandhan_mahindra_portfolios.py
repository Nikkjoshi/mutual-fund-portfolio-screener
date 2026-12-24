"""Purpose: check public disclosure resolution and visible failure behavior.

Input: fake public HTTP catalogue/page responses. Output: unittest results.
Run: python3 -m unittest discover -s tests -p test_pgim_bandhan_mahindra_portfolios.py
"""

import copy
import json
import unittest

import download_monthly_portfolios as base
from download_pgim_bandhan_mahindra_portfolios import build_adapters


SECTIONS = {"data": [{"Header": "Portfolios", "HeaderId": 2, "Sections": [
    {"SectionName": "Monthly Portfolio", "SectionId": "SECTION_747960037"}]}]}
ENTRY = {"title": "PGIM INDIA SMALL CAP FUND Nov 2026", "year": "2026", "month": "November",
         "displayStatus": True,
         "pdfPath": "https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM INDIA SMALL CAP FUND Nov 2026.xlsx"}


class FakeHTTP:
    def __init__(self, entries=None, page="", sections=None):
        self.sections = SECTIONS if sections is None else sections
        self.response = {"resultInfo": {"resultStatus": "1"}, "data": [
            {"tabName": "Equity", "content": [copy.deepcopy(ENTRY)] if entries is None else entries}]}
        self.page = page
        self.calls = []

    def json(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if url.endswith("/section"):
            return self.sections
        return self.response

    def text(self, url):
        self.calls.append((url, {}))
        if isinstance(self.page, Exception):
            raise self.page
        return self.page


class PublicAdapterTests(unittest.TestCase):
    def setUp(self):
        self.adapters = {a.key: a for a in build_adapters(base)}

    def test_pgim_resolves_exact_scheme_and_month_from_public_catalogue(self):
        http = FakeHTTP()
        candidate = self.adapters["pgim"].find(http, 2026, 11)
        self.assertEqual(candidate.url, ENTRY["pdfPath"])
        self.assertEqual(candidate.source_page, self.adapters["pgim"].source_page)
        request = http.calls[1][1]
        self.assertEqual(request["method"], "POST")
        self.assertEqual(json.loads(request["data"]), {
            "headerId": 2, "sectionId": "SECTION_747960037", "source": "W", "branchCode": None})

    def test_pgim_missing_month_is_not_published(self):
        with self.assertRaises(base.NotPublished):
            self.adapters["pgim"].find(FakeHTTP(), 2026, 10)

    def test_pgim_missing_scheme_and_malformed_catalogue_are_source_errors(self):
        for http in [FakeHTTP(entries=[]), FakeHTTP(sections={"data": "broken"})]:
            with self.subTest(http=http), self.assertRaises(base.SourceError):
                self.adapters["pgim"].find(http, 2026, 11)
        http = FakeHTTP()
        http.response = {"resultInfo": {"resultStatus": "0"}, "data": []}
        with self.assertRaises(base.SourceError):
            self.adapters["pgim"].find(http, 2026, 11)

    def test_pgim_rejects_inconsistent_date_nonofficial_url_and_duplicate(self):
        for update in [{"title": "PGIM INDIA SMALL CAP FUND Oct 2026"},
                       {"pdfPath": "https://example.com/nov2026.xlsx"}, {"pdfPath": ""}]:
            row = dict(ENTRY, **update)
            with self.subTest(update=update), self.assertRaises(base.SourceError):
                self.adapters["pgim"].find(FakeHTTP(entries=[row]), 2026, 11)
        row = dict(ENTRY, pdfPath="https://www.pgimindia.com/other.xlsx")
        with self.assertRaises(base.SourceError):
            self.adapters["pgim"].find(FakeHTTP(entries=[ENTRY, row]), 2026, 11)

    def test_bandhan_only_follows_public_anchor(self):
        page = '<h1>Bandhan Small Cap Fund 30 November 2026</h1><a href="/uploads/portfolio.xlsx">Download</a>'
        candidate = self.adapters["bandhan"].find(FakeHTTP(page=page), 2026, 11)
        self.assertEqual(candidate.url, "https://cmsnew.bandhanmutual.com/uploads/portfolio.xlsx")

    def test_bandhan_blocked_service_wrong_page_and_404_remain_visible(self):
        for page in ['<h1>Bandhan Small Cap Fund 30 November 2026</h1>', '<html>Maintenance</html>',
                     base.SourceError("HTTP 403 from source")]:
            with self.subTest(page=page), self.assertRaises(base.SourceError):
                self.adapters["bandhan"].find(FakeHTTP(page=page), 2026, 11)
        with self.assertRaises(base.NotPublished):
            self.adapters["bandhan"].find(FakeHTTP(page=base.SourceError("HTTP 404 from source")), 2026, 11)

    def test_mahindra_catalogue_is_explicit_and_bounded(self):
        adapter = self.adapters["mahindra"]
        for month in range(8, 12):
            candidate = adapter.find(FakeHTTP(), 2026, month)
            self.assertTrue(candidate.url.startswith("https://mahindramanulife.com/uploads/download/"))
            self.assertIn(f"2026-{month:02d}", adapter.supported_months)
        self.assertEqual(adapter.discovery_mode, "verified_public_url_catalogue")
        for month in [7, 12]:
            with self.assertRaisesRegex(base.SourceError, "unverified automated discovery"):
                adapter.find(FakeHTTP(), 2026, month)


if __name__ == "__main__":
    unittest.main()
