import unittest
import urllib.parse

import download_monthly_portfolios as base
from download_absl_dsp_portfolios import build_adapters


class FakeHttp:
    def __init__(self, page, payload=None):
        self.page = page
        self.payload = payload
        self.json_url = None

    def text(self, _url):
        return self.page

    def json(self, url):
        self.json_url = url
        return self.payload


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.absl, self.dsp = build_adapters(base)

    def absl_http(self, rows=None, page=None):
        return FakeHttp(
            page or '<li data-accordian-api="/postlogin/CustomApi/Resources/FactsheetAccordionById?id=new-id&amp;ctype=%2FIndividual"><h3>Monthly Portfolio</h3></li>',
            {"ReturnCode": "1", "AccordionList": rows if rows is not None else [{"ResourceLink": "Monthly Portfolios as on November 30, 2026", "pdfUrl": "https://abcscprod.azureedge.net/-/media/discovered--nov.zip"}]},
        )

    def dsp_http(self, anchors):
        return FakeHttp('<details><summary>Month End Portfolio Disclosures</summary>' + anchors + '</details>')

    def test_absl_discovers_current_api_and_keeps_media_path(self):
        http = self.absl_http()
        candidate = self.absl.find(http, 2026, 11)
        self.assertEqual(candidate.url, "https://mutualfund.adityabirlacapital.com/-/media/discovered--nov.zip")
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(http.json_url).query, keep_blank_values=True)
        self.assertEqual(query, {"id": ["new-id"], "ctype": ["/Individual"], "month": [""], "year": ["0"]})

    def test_absl_missing_month_is_not_published(self):
        with self.assertRaises(base.NotPublished):
            self.absl.find(self.absl_http(), 2026, 10)

    def test_absl_unhealthy_api_is_source_error(self):
        http = self.absl_http()
        for payload in [{"ReturnCode": "0", "AccordionList": []}, {"ReturnCode": "1", "AccordionList": []}, [], {"ReturnCode": "1", "AccordionList": [{}]}]:
            http.payload = payload
            with self.subTest(payload=payload), self.assertRaises(base.SourceError):
                self.absl.find(http, 2026, 11)

    def test_absl_missing_accordion_is_source_error(self):
        with self.assertRaises(base.SourceError):
            self.absl.find(self.absl_http(page="<html>Error</html>"), 2026, 11)

    def test_absl_rejects_unofficial_or_non_zip_link(self):
        for url in ["https://evil.example/file.zip", "https://mutualfund.adityabirlacapital.com/factsheet.pdf"]:
            http = self.absl_http([{"ResourceLink": "November 30, 2026", "pdfUrl": url}])
            with self.subTest(url=url), self.assertRaises(base.SourceError):
                self.absl.find(http, 2026, 11)

    def test_absl_ambiguous_month_is_source_error(self):
        rows = [{"ResourceLink": "November 30, 2026", "pdfUrl": "https://mutualfund.adityabirlacapital.com/a.zip"}, {"ResourceLink": "November 30, 2026", "pdfUrl": "https://mutualfund.adityabirlacapital.com/b.zip"}]
        with self.assertRaises(base.SourceError):
            self.absl.find(self.absl_http(rows), 2026, 11)

    def test_dsp_uses_month_label_not_changed_filename(self):
        http = self.dsp_http('<a href="/media/random-hash/changed.zip">Portfolio Details as on November 30, 2026</a>')
        candidate = self.dsp.find(http, 2026, 11)
        self.assertEqual(candidate.url, "https://www.dspim.com/media/random-hash/changed.zip")

    def test_dsp_ignores_other_disclosure_sections(self):
        http = self.dsp_http('<a href="/oct.zip">Portfolio Details as on October 31, 2026</a>')
        http.page += '<details><summary>Fortnightly Debt Portfolios</summary><a href="/wrong.zip">Portfolio Details as on November 30, 2026</a></details>'
        with self.assertRaises(base.NotPublished):
            self.dsp.find(http, 2026, 11)

    def test_dsp_healthy_archive_missing_month_is_not_published(self):
        http = self.dsp_http('<a href="/nov.zip">Portfolio Details as on November 30, 2026</a>')
        with self.assertRaises(base.NotPublished):
            self.dsp.find(http, 2026, 12)

    def test_dsp_changed_or_empty_page_is_source_error(self):
        for page in ['<html>Error</html>', '<details><summary>Month End Portfolio Disclosures</summary></details>']:
            with self.subTest(page=page), self.assertRaises(base.SourceError):
                self.dsp.find(FakeHttp(page), 2026, 11)

    def test_dsp_bad_or_ambiguous_link_is_source_error(self):
        for anchors in ['<a href="/nov.pdf">Portfolio Details as on November 30, 2026</a>', '<a href="https://evil.example/a.zip">Portfolio Details as on November 30, 2026</a>', '<a href="/a.zip">Portfolio Details as on November 30, 2026</a><a href="/b.zip">Portfolio Details as on November 30, 2026</a>']:
            with self.subTest(anchors=anchors), self.assertRaises(base.SourceError):
                self.dsp.find(self.dsp_http(anchors), 2026, 11)


if __name__ == "__main__":
    unittest.main()
