"""Verify official LIC, BOI and Union discovery without contacting live sources.

Purpose: preserve exact scheme/month selection and visible source failures.
Input: deterministic API/HTML examples.
Output: unittest results.
Run: python3 -m unittest discover -s tests -p test_lic_boi_union_portfolios.py
"""

import json
import unittest
import urllib.parse

import download_monthly_portfolios as base
from download_lic_boi_union_portfolios import build_adapters


class FakeHTTP:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def _next(self, url, kwargs):
        self.calls.append((url, kwargs))
        value = next(self.responses)
        if isinstance(value, Exception):
            raise value
        return value

    def text(self, url, **kwargs):
        return self._next(url, kwargs)

    def json(self, url, **kwargs):
        return self._next(url, kwargs)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.adapters = {adapter.key: adapter for adapter in build_adapters(base)}

    def test_bindings_are_adapter_instances(self):
        self.assertEqual(set(self.adapters), {"lic", "boi", "union"})
        self.assertTrue(all(isinstance(adapter, base.Adapter) for adapter in self.adapters.values()))

    def test_lic_relative_url_and_explicit_post_month(self):
        http = FakeHTTP('<a href="/assets/LEESCF09-12-2026-19:00:54.xlsx">LICMF Small Cap Fund - Monthly Portfolio Equity as on November 30, 2026</a>')
        result = self.adapters["lic"].find(http, 2026, 11)
        self.assertEqual(result.url, "https://www.licmf.com/assets/LEESCF09-12-2026-19:00:54.xlsx")
        self.assertEqual(http.calls[0][1]["method"], "POST")
        form = urllib.parse.parse_qs(http.calls[0][1]["data"].decode())
        self.assertEqual(form["scheme_code"], ["LEESCF"])
        self.assertEqual(form["month"], ["11"])

    def test_lic_blank_or_explicit_missing_response(self):
        for response in ("", " \n", "<p>No records found</p>"):
            with self.subTest(response=response), self.assertRaises(base.NotPublished):
                self.adapters["lic"].find(FakeHTTP(response), 2026, 11)

    def test_lic_rejects_changed_response(self):
        with self.assertRaises(base.SourceError):
            self.adapters["lic"].find(FakeHTTP("<html>Unexpected login page</html>"), 2026, 11)

    def test_lic_rejects_wrong_scheme_and_month(self):
        variants = (
            ("LEEMCF", "LICMF Mid Cap Fund", "November"),
            ("LEESCF", "LICMF Small Cap Fund", "October"),
            ("LEESCFOTHER", "LICMF Small Cap Fund", "November"),
        )
        for code, name, month in variants:
            fragment = f'<a href="/{code}09-12-2026.xlsx">{name} - Monthly Portfolio Equity as on {month} 30, 2026</a>'
            with self.subTest(code=code, month=month), self.assertRaises(base.SourceError):
                self.adapters["lic"].find(FakeHTTP(fragment), 2026, 11)

    def test_lic_conflicting_urls_fail(self):
        fragment = ''.join(f'<a href="/LEESCF{i}.xlsx">LICMF Small Cap Fund - Monthly Portfolio as on November 30, 2026</a>' for i in (1, 2))
        with self.assertRaises(base.SourceError):
            self.adapters["lic"].find(FakeHTTP(fragment), 2026, 11)

    @staticmethod
    def boi_payload(rows, length=None):
        return {"d": json.dumps({"Documents": rows, "Length": len(rows) if length is None else length})}

    def test_boi_double_encoded_catalogue_and_relative_url(self):
        rows = [
            {"DocName": "BOI AXA LIQUID PORTFOLIO 30-NOVEMBER-2026", "FolderUrl": "/liquid.xlsx"},
            {"DocName": "MONTHLY-PORTFOLIO - 30-NOVEMBER-2026", "FolderUrl": "/monthly.xlsx?sfvrsn=4"},
            {"DocName": "MONTHLY-PORTFOLIO - 31-OCTOBER-2026", "FolderUrl": "/oct.xlsx"},
        ]
        http = FakeHTTP(self.boi_payload(rows))
        result = self.adapters["boi"].find(http, 2026, 11)
        self.assertEqual(result.url, "https://www.boimf.in/monthly.xlsx?sfvrsn=4")
        self.assertEqual(json.loads(http.calls[0][1]["data"])["folderName"], "MONTHLY PORTFOLIO")

    def test_boi_complete_empty_catalogue_is_not_published(self):
        with self.assertRaises(base.NotPublished):
            self.adapters["boi"].find(FakeHTTP(self.boi_payload([])), 2026, 11)

    def test_boi_pagination(self):
        http = FakeHTTP(
            self.boi_payload([{"DocName": "MONTHLY-PORTFOLIO - 31-OCTOBER-2026", "FolderUrl": "/oct.xlsx"}], 2),
            self.boi_payload([{"DocName": "MONTHLY-PORTFOLIO - 30-NOVEMBER-2026", "FolderUrl": "/nov.xlsx"}], 2),
        )
        result = self.adapters["boi"].find(http, 2026, 11)
        self.assertTrue(result.url.endswith("/nov.xlsx"))
        self.assertEqual(json.loads(http.calls[1][1]["data"])["pagno"], 1)

    def test_boi_repeated_incomplete_page_fails(self):
        response = self.boi_payload([{"DocName": "OTHER", "FolderUrl": "/old.xlsx"}], 2)
        with self.assertRaises(base.SourceError):
            self.adapters["boi"].find(FakeHTTP(response, response), 2026, 11)

    def test_boi_malformed_response_is_source_error(self):
        for response in ({}, {"d": "not JSON"}, {"d": {"Documents": {}, "Length": 0}}, self.boi_payload([{}])):
            with self.subTest(response=response), self.assertRaises(base.SourceError):
                self.adapters["boi"].find(FakeHTTP(response), 2026, 11)

    def test_boi_conflicting_urls_fail(self):
        rows = [{"DocName": "MONTHLY-PORTFOLIO - 30-NOVEMBER-2026", "FolderUrl": href} for href in ("/one.xlsx", "/two.xlsx")]
        with self.assertRaises(base.SourceError):
            self.adapters["boi"].find(FakeHTTP(self.boi_payload(rows)), 2026, 11)

    def test_union_exact_scheme_and_relative_url(self):
        rows = [
            {"Title": "Monthly Portfolio Report Union Small Cap Fund of Funds 30-11-2026", "Url": "/wrong.xlsx"},
            {"Title": "Monthly Portfolio Report Union Small Cap Fund 30-11-2026", "Url": "/correct.xlsx?sfvrsn=2"},
            {"Title": "Monthly Portfolio Report Union Small Cap Fund 31-10-2026", "Url": "/old.xlsx"},
        ]
        http = FakeHTTP({"value": rows})
        result = self.adapters["union"].find(http, 2026, 11)
        self.assertEqual(result.url, "https://www.unionmf.com/correct.xlsx?sfvrsn=2")
        self.assertIn("contains(Title,'Monthly Portfolio Report Union Small Cap Fund')", urllib.parse.unquote_plus(http.calls[0][0]))

    def test_union_absent_month_is_not_published(self):
        with self.assertRaises(base.NotPublished):
            self.adapters["union"].find(FakeHTTP({"value": []}), 2026, 11)

    def test_union_follows_odata_next_page(self):
        http = FakeHTTP(
            {"value": [], "@odata.nextLink": "/api/downloads/documents?$skip=20"},
            {"value": [{"Title": "Monthly Portfolio Report Union Small Cap Fund 30-11-2026", "Url": "/nov.xlsx"}]},
        )
        result = self.adapters["union"].find(http, 2026, 11)
        self.assertTrue(result.url.endswith("/nov.xlsx"))
        self.assertEqual(http.calls[1][0], "https://www.unionmf.com/api/downloads/documents?$skip=20")

    def test_union_pagination_loop_fails(self):
        response = {"value": [], "@odata.nextLink": "/api/downloads/documents?page=2"}
        with self.assertRaises(base.SourceError):
            self.adapters["union"].find(FakeHTTP(response, response), 2026, 11)

    def test_union_malformed_catalogue_is_source_error(self):
        for response in ([], {}, {"value": {}}, {"value": [{}]}):
            with self.subTest(response=response), self.assertRaises(base.SourceError):
                self.adapters["union"].find(FakeHTTP(response), 2026, 11)

    def test_union_conflicting_files_are_not_selected_arbitrarily(self):
        rows = [{"Title": "Monthly Portfolio Report Union Small Cap Fund 30-11-2026", "Url": href} for href in ("/one.xlsx", "/two.xlsx")]
        with self.assertRaises(base.SourceError):
            self.adapters["union"].find(FakeHTTP({"value": rows}), 2026, 11)

    def test_transport_failure_remains_source_error(self):
        for adapter in self.adapters.values():
            with self.subTest(key=adapter.key), self.assertRaises(base.SourceError):
                adapter.find(FakeHTTP(base.SourceError("HTTP 503")), 2026, 11)


if __name__ == "__main__":
    unittest.main()
