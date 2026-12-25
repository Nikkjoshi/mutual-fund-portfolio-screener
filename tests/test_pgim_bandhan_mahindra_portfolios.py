"""Purpose: check public disclosure resolution and visible failure behavior.

Input: fake public HTTP catalogue/page responses. Output: unittest results.
Run: python3 -m unittest discover -s tests -p test_pgim_bandhan_mahindra_portfolios.py
"""

import base64
import copy
import json
import unittest

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

import download_monthly_portfolios as base
from download_pgim_bandhan_mahindra_portfolios import build_adapters


SECTIONS = {"data": [{"Header": "Portfolios", "HeaderId": 2, "Sections": [
    {"SectionName": "Monthly Portfolio", "SectionId": "SECTION_747960037"}]}]}
ENTRY = {"title": "PGIM INDIA SMALL CAP FUND Nov 2026", "year": "2026", "month": "November",
         "displayStatus": True,
         "pdfPath": "https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM INDIA SMALL CAP FUND Nov 2026.xlsx"}
MAHINDRA_FILES = [
    {"title": "Monthly Portfolio Disclosure - August, 2026", "status": 1,
     "fileUrl": "https://mahindramanulife.com/uploads/download/aug.xlsx"},
    {"title": "Monthly Portfolio Disclosure - September, 2026", "status": 1,
     "fileUrl": "https://mahindramanulife.com/uploads/download/sep.xlsx"},
    {"title": "Monthly Portfolio Disclosure - October, 2026", "status": 1,
     "fileUrl": "https://www.mahindramanulife.com/uploads/download/oct.xlsx"},
    {"title": "Monthly Portfolio Disclosure - November, 2026", "status": 1,
     "fileUrl": "https://mahindramanulife.com/uploads/download/nov.xlsx"},
]


def mahindra_response(files=None, include_category=True):
    categories = [{"categoryName": "Other", "status": 1, "files": [], "subcategories": []}]
    if include_category:
        categories.append({
            "categoryName": "MANDATORY DISCLOSURES", "status": 1, "files": [], "subcategories": [{
                "categoryName": "Portfolio Disclosure", "status": 1, "files": [], "subcategories": [{
                    "categoryName": "Monthly Portfolio Disclosure", "status": 1, "files": [],
                    "subcategories": [{
                        "categoryName": "2026", "status": 1, "files": [],
                        "subcategories": [{"categoryName": "Monthly", "status": 1,
                                           "files": list(MAHINDRA_FILES if files is None else files),
                                           "subcategories": []}],
                    }],
                }],
            }],
        })
    payload = {"status": 1, "message": "ok", "correlationId": "x", "data": categories}
    raw = json.dumps(payload).encode()
    padder = padding.PKCS7(128).padder()
    padded = padder.update(raw) + padder.finalize()
    cipher = Cipher(algorithms.AES(b"mahindra2024mahindra2024mahindra"), modes.CBC(b"hasnainsheikh202"))
    encryptor = cipher.encryptor()
    return {"payload": base64.b64encode(encryptor.update(padded) + encryptor.finalize()).decode()}


class FakeHTTP:
    def __init__(self, entries=None, page="", sections=None, mahindra=None):
        self.sections = SECTIONS if sections is None else sections
        self.response = {"resultInfo": {"resultStatus": "1"}, "data": [
            {"tabName": "Equity", "content": [copy.deepcopy(ENTRY)] if entries is None else entries}]}
        self.mahindra = mahindra_response() if mahindra is None else mahindra
        self.page = page
        self.calls = []

    def json(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if url.endswith("/section"):
            return self.sections
        if url.endswith("/preLogin/downloads"):
            if isinstance(self.mahindra, Exception):
                raise self.mahindra
            return self.mahindra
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

    def test_mahindra_official_api_resolves_exact_month(self):
        adapter = self.adapters["mahindra"]
        expected = {
            8: "https://mahindramanulife.com/uploads/download/aug.xlsx",
            9: "https://mahindramanulife.com/uploads/download/sep.xlsx",
            10: "https://www.mahindramanulife.com/uploads/download/oct.xlsx",
            11: "https://mahindramanulife.com/uploads/download/nov.xlsx",
        }
        for month, url in expected.items():
            http = FakeHTTP()
            candidate = adapter.find(http, 2026, month)
            self.assertEqual(candidate.url, url)
            self.assertEqual(candidate.title, f"Monthly Portfolio Disclosure - {['', '', '', '', '', '', '', '', 'August', 'September', 'October', 'November'][month]}, 2026")
            self.assertEqual(http.calls[0][0], adapter.api_url)

    def test_mahindra_missing_month_is_not_published(self):
        with self.assertRaises(base.NotPublished):
            self.adapters["mahindra"].find(FakeHTTP(), 2026, 7)

    def test_mahindra_malformed_or_changed_catalogue_is_source_error(self):
        for http in [
            FakeHTTP(mahindra={"payload": "not-base64"}),
            FakeHTTP(mahindra=mahindra_response(include_category=False)),
            FakeHTTP(mahindra=base.SourceError("network down")),
        ]:
            with self.subTest(http=http), self.assertRaises(base.SourceError):
                self.adapters["mahindra"].find(http, 2026, 11)

    def test_mahindra_rejects_duplicate_and_nonofficial_url(self):
        duplicate = dict(MAHINDRA_FILES[3], fileUrl="https://mahindramanulife.com/uploads/other.xlsx")
        for files in [MAHINDRA_FILES + [duplicate],
                      [dict(MAHINDRA_FILES[3], fileUrl="https://example.com/nov.xlsx")]]:
            with self.subTest(files=len(files)), self.assertRaises(base.SourceError):
                self.adapters["mahindra"].find(FakeHTTP(mahindra=mahindra_response(files=files)), 2026, 11)


if __name__ == "__main__":
    unittest.main()
